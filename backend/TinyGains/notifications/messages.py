"""The words of every reminder. Kind and calm; nothing private is ever put in a reminder."""
from django.conf import settings


def app_link(path):
    return f"{settings.FRONTEND_URL.rstrip('/')}{path}"


def build(kind, name=''):
    """Returns {title, body, url, tag} for 'daily', 'sunday' or 'test'."""
    first = (name or '').strip().split(' ')[0]
    hello = f'Hi {first},' if first else 'Hello,'

    if kind == 'daily':
        return {
            'title': 'Your evening check-in',
            'body': "A gentle nudge: tick what you did today and write a line or two. "
                    "It takes about two minutes. Missing once is fine. Let's not miss twice.",
            'url': '/today',
            'tag': 'tiny-gains-daily',
            'hello': hello,
        }
    if kind == 'sunday':
        return {
            'title': 'Time to plan your week',
            'body': 'Look back at last week, then choose a few things for Monday to Sunday. '
                    'A smaller plan you finish beats a big plan you abandon.',
            'url': '/plan',
            'tag': 'tiny-gains-sunday',
            'hello': hello,
        }
    return {
        'title': 'Tiny Gains test reminder',
        'body': 'This is a test. If you can read it, your reminders are working.',
        'url': '/settings/reminders',
        'tag': 'tiny-gains-test',
        'hello': hello,
    }


def email_text(message):
    return (
        f"{message['hello']}\n\n"
        f"{message['body']}\n\n"
        f"Open Tiny Gains: {app_link(message['url'])}\n\n"
        f"You chose to get these reminders. Change the times or stop them any time:\n"
        f"{app_link('/settings/reminders')}\n"
    )