from rest_framework.permissions import SAFE_METHODS, BasePermission


class IsAuthor(BasePermission):
    def has_object_permission(self, request, view, obj):
        return obj.author_id == request.user.pk


class CanModerateComment(BasePermission):
    """Only the author edits a comment. The owner of the post may also delete it."""

    def has_object_permission(self, request, view, comment):
        if request.method in SAFE_METHODS or comment.author_id == request.user.pk:
            return True
        return request.method == "DELETE" and comment.post.author_id == request.user.pk
