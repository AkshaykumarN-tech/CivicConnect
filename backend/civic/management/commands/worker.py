import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections, DatabaseError
from civic.workflow import run_one
from civic.media import extract_one

class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--once",action="store_true")

    def handle(self,*args,**opts):
        while True:
            close_old_connections()
            try:
                busy=extract_one()
                busy=run_one() or busy
            except DatabaseError:
                self.stderr.write("Database unavailable. Retrying.")
                busy=False
            if opts["once"]:
                return
            if not busy:
                time.sleep(2)
