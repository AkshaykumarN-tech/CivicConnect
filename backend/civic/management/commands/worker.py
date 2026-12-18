import time
from django.core.management.base import BaseCommand
from django.db import close_old_connections, DatabaseError
from civic.workflow import run_one, recover_unstaffed_routes
from civic.media import extract_one

class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("--once",action="store_true")

    def handle(self,*args,**opts):
        next_check=0
        while True:
            close_old_connections()
            try:
                if time.monotonic()>=next_check:
                    recovered=recover_unstaffed_routes()
                    if recovered:
                        self.stdout.write(f"Recovered department routing for {recovered} petitions.")
                    next_check=time.monotonic()+60
                busy=extract_one()
                busy=run_one() or busy
            except DatabaseError:
                self.stderr.write("Database unavailable. Retrying.")
                busy=False
            if opts["once"]:
                return
            if not busy:
                time.sleep(2)
