from getpass import getpass

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accounts.models import UserProfile


class Command(BaseCommand):
    help = 'Creates an Admin / Operations user with UserProfile(role="ADMIN") in PostgreSQL.'

    def add_arguments(self, parser):
        parser.add_argument('--username', type=str, help='Admin username')
        parser.add_argument('--password', type=str, help='Admin password')
        parser.add_argument('--email', type=str, default='', help='Optional email address')

    @transaction.atomic
    def handle(self, *args, **options):
        username = (options.get('username') or '').strip()
        if not username:
            username = input('Admin username: ').strip()

        if not username:
            raise CommandError('Username cannot be empty.')

        if User.objects.filter(username=username).exists():
            raise CommandError(f'User "{username}" already exists.')

        password = options.get('password')
        if not password:
            password = getpass('Admin password: ')
            confirm = getpass('Confirm password: ')
            if password != confirm:
                raise CommandError('Passwords do not match.')

        if len(password) < 4:
            raise CommandError('Password must be at least 4 characters.')

        email = (options.get('email') or '').strip()

        user = User.objects.create_superuser(
            username=username,
            email=email,
            password=password,
        )
        UserProfile.objects.create(
            user=user,
            role='ADMIN',
            phone=None,
        )

        self.stdout.write(
            self.style.SUCCESS(f'Admin account "{user.username}" created successfully in PostgreSQL.')
        )
