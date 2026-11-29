import os

import psycopg2
from psycopg2 import sql
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create the configured PostgreSQL database if it does not exist."

    def handle(self, *args, **options):
        config = settings.DATABASES["default"]
        if "postgresql" not in config["ENGINE"]:
            self.stdout.write("Skipping: not using PostgreSQL.")
            return

        name = config["NAME"]
        maintenance_name = os.getenv("MAINTENANCE_DB", "postgres")
        params = {
            "host": config["HOST"],
            "port": config["PORT"] or "5432",
            "user": config["USER"],
            "password": config["PASSWORD"],
            "dbname": maintenance_name,
        }

        try:
            with psycopg2.connect(**params) as connection:
                connection.autocommit = True
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT 1 FROM pg_database WHERE datname = %s", (name,)
                    )
                    if cursor.fetchone():
                        self.stdout.write(f"Database '{name}' already exists.")
                        return
                    cursor.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
                    self.stdout.write(self.style.SUCCESS(f"Created database '{name}'."))
        except psycopg2.Error as exc:
            raise CommandError(
                f"Could not ensure database '{name}' exists: {exc}. "
                "Check DB_USER has CREATEDB privilege or create the database manually."
            ) from exc
