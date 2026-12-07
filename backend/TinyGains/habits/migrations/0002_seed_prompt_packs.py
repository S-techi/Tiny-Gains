from django.db import migrations

PACKS = [
    ('observation', 'Observation', 'I am becoming someone who notices details.', [
        'What did you observe today?',
        'What do you think you missed?',
        'What will you look at differently tomorrow?',
    ]),
    ('reading', 'Reading', 'I am becoming someone who reads every day.', [
        'What did you read?',
        'Which idea stuck?',
        "What didn't you understand?",
    ]),
    ('fitness', 'Fitness', 'I am becoming someone who looks after my body.', [
        'What did you do?',
        'How did your body feel?',
        'What held you back?',
    ]),
    ('public-speaking', 'Public speaking', 'I am becoming someone who speaks with confidence.', [
        'When did you speak up?',
        'What went well?',
        'Where did you hesitate?',
    ]),
    ('coding', 'Coding', 'I am becoming someone who builds things with code.', [
        'What did you build?',
        'Which bug beat you?',
        'What will you study next?',
    ]),
    ('finance', 'Finance', 'I am becoming someone who is in control of my money.', [
        'What did you spend or save?',
        'Was anything unplanned?',
        'What will you track tomorrow?',
    ]),
    ('faith-mindfulness', 'Faith / mindfulness', 'I am becoming someone who pauses and stays grounded.', [
        'What moment made you pause?',
        'What are you grateful for?',
        'Where were you distracted?',
    ]),
    ('writing', 'Writing', 'I am becoming someone who writes every day.', [
        'What did you write?',
        'Which sentence are you proud of?',
        'What was hard to say?',
    ]),
]


def seed(apps, schema_editor):
    PromptPack = apps.get_model('habits', 'PromptPack')
    Prompt = apps.get_model('habits', 'Prompt')
    for order, (key, title, identity, questions) in enumerate(PACKS):
        pack, _ = PromptPack.objects.update_or_create(
            key=key,
            defaults={'title': title, 'identity_suggestion': identity, 'sort_order': order},
        )
        for position, text in enumerate(questions):
            Prompt.objects.update_or_create(
                pack=pack,
                question_text=text,
                defaults={'sort_order': position},
            )


def unseed(apps, schema_editor):
    apps.get_model('habits', 'PromptPack').objects.all().delete()


class Migration(migrations.Migration):

    dependencies = [
        ('habits', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(seed, unseed),
    ]