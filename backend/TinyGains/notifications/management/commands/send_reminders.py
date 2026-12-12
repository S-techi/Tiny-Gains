import time

from django.core.management.base import BaseCommand

from notifications import service


class Command(BaseCommand):
    help = 'Send the reminders that are due. Run it every minute (cron or Task Scheduler), or use --loop.'

    def add_arguments(self, parser):
        parser.add_argument('--loop', action='store_true', help='Keep running and check again every --interval seconds.')
        parser.add_argument('--interval', type=int, default=60, help='Seconds between checks with --loop (default 60).')
        parser.add_argument('--dry-run', action='store_true', help='Show what would be sent. Sends nothing and marks nothing.')

    def handle(self, *args, **options):
        def once():
            counts = service.run(dry_run=options['dry_run'])
            self.stdout.write(
                f"checked {counts['checked']}, daily {counts['daily_sent']}, "
                f"sunday {counts['sunday_sent']}, skipped {counts['skipped']}"
                + (' (dry run)' if options['dry_run'] else '')
            )

        if not options['loop']:
            once()
            return
        self.stdout.write(f"Sending reminders every {options['interval']} seconds. Press Ctrl+C to stop.")
        try:
            while True:
                once()
                time.sleep(max(10, options['interval']))
        except KeyboardInterrupt:
            self.stdout.write('Stopped.')