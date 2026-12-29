"""
Management command to generate a human-readable `database.sql` snapshot
from the live PostgreSQL database (`beacon_db`).

Can be re-run anytime:
    python manage.py export_database_sql

Security:
- Replaces password hashes in `auth_user` with `[DISEMBUNYIKAN]`.
- Omits row data from `django_session`.
- Explicitly marks the file as documentation-only (NOT a backup).
"""
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import connection
from django.utils import timezone

TABLE_FUNCTIONS: Dict[str, str] = {
    "core_location": "Menyimpan titik lokasi (pos ambulans, rumah sakit, landmark, titik kejadian, dan zona uji terisolasi).",
    "core_roadsegment": "Menyimpan segmen jalan antar lokasi beserta jarak, kecepatan dasar, simulasi kemacetan, dan hambatan.",
    "core_ambulance": "Menyimpan data armada ambulans, kru, level peralatan (ALS/BLS), status kesiapan, dan posisi terkini.",
    "core_emergencyrequest": "Menyimpan laporan permintaan darurat masuk, tingkat prioritas, lokasi kejadian, RS tujuan, dan status.",
    "core_mission": "Menyimpan penugasan misi yang menghubungkan permintaan darurat, ambulans, rute terpilih, jarak, ETA, dan waktu.",
    "core_activitylog": "Menyimpan log aktivitas operasional dan aktivitas simulasi untuk audit dan feed dashboard.",
    "auth_user": "Tabel bawaan Django untuk akun pengguna (Administrator/Superuser dan Operator).",
    "auth_group": "Tabel bawaan Django untuk pengelompokan peran pengguna (Operator, Administrator).",
    "auth_group_permissions": "Tabel bawaan Django untuk relasi hak akses pada setiap grup.",
    "auth_permission": "Tabel bawaan Django untuk daftar izin model.",
    "auth_user_groups": "Tabel bawaan Django untuk relasi pengguna ke grup peran.",
    "auth_user_user_permissions": "Tabel bawaan Django untuk izin khusus per pengguna.",
    "django_admin_log": "Tabel bawaan Django untuk mencatat riwayat perubahan di panel Django Admin.",
    "django_content_type": "Tabel bawaan Django untuk metadata model aplikasi.",
    "django_migrations": "Tabel bawaan Django untuk mencatat riwayat migrasi skema yang telah diterapkan.",
    "django_session": "Tabel bawaan Django untuk menyimpan sesi login persisten pengguna.",
}


def _sql_literal(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, bool):
        return "TRUE" if val else "FALSE"
    if isinstance(val, (int, float, Decimal)):
        return str(val)
    if isinstance(val, (datetime, date)):
        return "'" + val.isoformat().replace("'", "''") + "'"
    text = str(val).replace("'", "''")
    return f"'{text}'"


class Command(BaseCommand):
    help = "Generate a readable, sanitized database.sql file from the live PostgreSQL database."

    def add_arguments(self, parser):
        parser.add_argument(
            "--output",
            default=str(Path(settings.BASE_DIR) / "database.sql"),
            help="Lokasi file output SQL (default: database.sql di root project).",
        )

    def handle(self, *args, **options):
        output_path = Path(options["output"])
        lines: List[str] = [
            "-- =============================================================================",
            "-- BEACON DATABASE SNAPSHOT (UNTUK DIBACA / DOKUMENTASI)",
            "-- PERINGATAN: FILE INI HANYA UNTUK DIBACA, BUKAN UNTUK BACKUP / RESTORE.",
            "-- Password dan hash di auth_user diganti dengan '[DISEMBUNYIKAN]'.",
            "-- Isi tabel django_session sengaja tidak disertakan.",
            f"-- Dihasilkan pada: {timezone.now().isoformat()}",
            f"-- Database: {connection.settings_dict.get('NAME')}",
            "-- =============================================================================",
            "",
        ]

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT tablename
                FROM pg_tables
                WHERE schemaname = 'public'
                ORDER BY
                    CASE WHEN tablename LIKE 'core_%' THEN 0 ELSE 1 END,
                    tablename
                """
            )
            tables = [row[0] for row in cursor.fetchall()]

            for table in tables:
                fn_desc = TABLE_FUNCTIONS.get(table, "Tabel sistem PostgreSQL/Django.")
                lines.append("-- -----------------------------------------------------------------------------")
                lines.append(f"-- Tabel: {table}")
                lines.append(f"-- Fungsi: {fn_desc}")

                # Fetch columns
                cursor.execute(
                    """
                    SELECT
                        a.attname AS column_name,
                        pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
                        a.attnotnull AS not_null,
                        pg_get_expr(d.adbin, d.adrelid) AS default_expr
                    FROM pg_attribute a
                    JOIN pg_class c ON a.attrelid = c.oid
                    JOIN pg_namespace n ON c.relnamespace = n.oid
                    LEFT JOIN pg_attrdef d ON a.attrelid = d.adrelid AND a.attnum = d.adnum
                    WHERE n.nspname = 'public'
                      AND c.relname = %s
                      AND a.attnum > 0
                      AND NOT a.attisdropped
                    ORDER BY a.attnum
                    """,
                    [table],
                )
                cols = cursor.fetchall()

                # Fetch table-level constraints (PK, UNIQUE, CHECK, FK)
                cursor.execute(
                    """
                    SELECT con.conname, con.contype, pg_get_constraintdef(con.oid, true)
                    FROM pg_constraint con
                    JOIN pg_class c ON con.conrelid = c.oid
                    JOIN pg_namespace n ON c.relnamespace = n.oid
                    WHERE n.nspname = 'public'
                      AND c.relname = %s
                      AND con.contype IN ('p', 'u', 'c', 'f')
                    ORDER BY
                        CASE con.contype
                            WHEN 'p' THEN 0
                            WHEN 'u' THEN 1
                            WHEN 'f' THEN 2
                            ELSE 3
                        END,
                        con.conname
                    """,
                    [table],
                )
                constraints = cursor.fetchall()

                # Row count
                cursor.execute(f'SELECT COUNT(*) FROM "{table}"')
                row_count = cursor.fetchone()[0]
                lines.append(f"-- Jumlah baris: {row_count}")
                lines.append("-- -----------------------------------------------------------------------------")

                col_defs: List[str] = []
                for col_name, data_type, not_null, default_expr in cols:
                    parts = [f'    "{col_name}" {data_type}']
                    if default_expr:
                        parts.append(f"DEFAULT {default_expr}")
                    if not_null:
                        parts.append("NOT NULL")
                    col_defs.append(" ".join(parts))

                for con_name, _con_type, con_def in constraints:
                    col_defs.append(f'    CONSTRAINT "{con_name}" {con_def}')

                lines.append(f'CREATE TABLE "{table}" (')
                lines.append(",\n".join(col_defs))
                lines.append(");")
                lines.append("")

                if table == "django_session":
                    lines.append("-- [Isi tabel django_session sengaja tidak disertakan demi keamanan session]")
                    lines.append("")
                    continue

                if row_count == 0:
                    lines.append(f"-- (Tidak ada baris data pada tabel {table})")
                    lines.append("")
                    continue

                col_names = [c[0] for c in cols]
                col_list_sql = ", ".join(f'"{c}"' for c in col_names)
                cursor.execute(f'SELECT {col_list_sql} FROM "{table}" ORDER BY 1')
                rows = cursor.fetchall()

                for row in rows:
                    formatted_vals: List[str] = []
                    for col_name, val in zip(col_names, row):
                        if table == "auth_user" and col_name == "password":
                            formatted_vals.append("'[DISEMBUNYIKAN]'")
                        else:
                            formatted_vals.append(_sql_literal(val))
                    vals_sql = ", ".join(formatted_vals)
                    lines.append(f'INSERT INTO "{table}" ({col_list_sql}) VALUES ({vals_sql});')
                lines.append("")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        self.stdout.write(
            self.style.SUCCESS(
                f"Berhasil menghasilkan {output_path} ({len(tables)} tabel diekspor)."
            )
        )
