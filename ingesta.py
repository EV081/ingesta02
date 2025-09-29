import os
import sys
import csv
from datetime import datetime
import boto3
import pymysql

def getenv(name, default=None, required=False):
    v = os.getenv(name, default)
    if required and (v is None or v == ""):
        print(f"[ERROR] Falta variable de entorno: {name}", file=sys.stderr)
        sys.exit(2)
    return v

def main():
    mysql_host = getenv("MYSQL_HOST", required=True)
    mysql_port = int(getenv("MYSQL_PORT", "3306"))
    mysql_user = getenv("MYSQL_USER", required=True)
    mysql_password = getenv("MYSQL_PASSWORD", required=True)
    mysql_db = getenv("MYSQL_DB", required=True)
    mysql_table = getenv("MYSQL_TABLE", required=True)

    bucket = getenv("BUCKET_NAME", required=True)
    s3_prefix = getenv("S3_PREFIX", "exports/").strip("/")
    out_dir = getenv("OUTPUT_DIR", "/data/export")

    Path = __import__("pathlib").Path
    Path(out_dir).mkdir(parents=True, exist_ok=True)

    ts = datetime.utcnow().strftime("%Y%m%d-%H%M%S")
    filename = f"export-{mysql_table}-{ts}.csv"
    local_path = str(Path(out_dir) / filename)
    s3_key = f"{s3_prefix}/{mysql_table}/{filename}"

    print("[INFO] Conectando a MySQL...")
    conn = pymysql.connect(
        host=mysql_host,
        port=mysql_port,
        user=mysql_user,
        password=mysql_password,
        database=mysql_db,
        cursorclass=pymysql.cursors.Cursor,
        charset="utf8mb4",
        autocommit=False,
        read_timeout=600,
        write_timeout=600,
    )

    try:
        with conn.cursor() as cur:
            cur.execute(f"SELECT * FROM `{mysql_table}`")
            # Obtener nombres de columnas
            columns = [desc[0] for desc in cur.description]

            print(f"[INFO] Exportando a CSV: {local_path}")
            with open(local_path, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(columns)

                rows = cur.fetchmany(1000)
                total = 0
                while rows:
                    writer.writerows(rows)
                    total += len(rows)
                    rows = cur.fetchmany(5000)
                print(f"[INFO] Filas exportadas: {total}")

    finally:
        conn.close()

    print(f"[INFO] Subiendo a S3 s3://{bucket}/{s3_key}")
    s3 = boto3.client("s3")
    s3.upload_file(local_path, bucket, s3_key)
    print("[OK] Ingesta completada")
    print(f"[RESULT] local_file={local_path}")
    print(f"[RESULT] s3_uri=s3://{bucket}/{s3_key}")

if __name__ == "__main__":
    main()