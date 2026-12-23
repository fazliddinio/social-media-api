"""
Celery tasks for post-related async operations.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def process_media_upload(self, media_id: str):
    """
    Process uploaded media: resize image, generate thumbnail.
    Runs asynchronously after upload so the API response is fast.
    """
    try:
        from apps.posts.models import Media
        from PIL import Image
        import io

        media = Media.objects.get(id=media_id)

        if media.media_type == "image" and media.file:
            # Open image and get dimensions
            img = Image.open(media.file)
            media.width = img.width
            media.height = img.height
            media.save(update_fields=["width", "height"])

            logger.info("Processed media %s: %dx%d", media_id, img.width, img.height)

    except Exception as exc:
        logger.error("Failed to process media %s: %s", media_id, exc)
        raise self.retry(exc=exc)


@shared_task
def delete_s3_files(file_keys: list):
    """Delete files from S3 when a post is deleted."""
    try:
        from django.core.files.storage import default_storage

        for key in file_keys:
            default_storage.delete(key)
        logger.info("Deleted %d files from storage", len(file_keys))
    except Exception as exc:
        logger.error("Failed to delete S3 files: %s", exc)


@shared_task
def delete_old_soft_deleted_posts():
    """
    Periodic task: permanently delete posts that were soft-deleted
    more than 30 days ago. Runs daily via Celery Beat.
    """
    from django.utils import timezone
    from datetime import timedelta
    from apps.posts.models import Post

    threshold = timezone.now() - timedelta(days=30)
    old_posts = Post.objects.filter(
        is_deleted=True,
        deleted_at__lt=threshold,
    )
    count = old_posts.count()

    # Collect media file keys for cleanup
    from apps.posts.models import Media
    file_keys = list(
        Media.objects.filter(post__in=old_posts).values_list("file", flat=True)
    )

    old_posts.delete()

    # Delete associated files from storage
    if file_keys:
        delete_s3_files.delay(file_keys)

    logger.info("Permanently deleted %d old soft-deleted posts", count)
