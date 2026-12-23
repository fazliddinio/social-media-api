"""
Django signals for the users app.

WHY signals: Signals decouple side effects from the main model logic.
When a user is created, we might want to send a welcome email, create
default settings, etc. — without cluttering the model or view code.
"""

import logging

from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

logger = logging.getLogger(__name__)

User = get_user_model()


@receiver(post_save, sender=User)
def user_post_save(sender, instance, created, **kwargs):
    """Log new user creation. Additional setup can be added here."""
    if created:
        logger.info("New user registered: @%s (%s)", instance.username, instance.email)
