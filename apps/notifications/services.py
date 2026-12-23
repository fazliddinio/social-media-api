from .models import Notification


def notify(recipient, actor, kind, post=None, comment=None):
    """Tell someone what happened, in the same transaction as the thing itself.

    Doing the same thing twice, such as liking, unliking and liking again, notifies only once.
    """
    if recipient == actor:
        return
    event = {"recipient": recipient, "actor": actor, "kind": kind, "post": post, "comment": comment}
    if not Notification.objects.filter(**_match(event)).exists():
        Notification.objects.create(**event)


def _match(event):
    return {
        (field if value is not None else f"{field}__isnull"): (value if value is not None else True)
        for field, value in event.items()
    }
