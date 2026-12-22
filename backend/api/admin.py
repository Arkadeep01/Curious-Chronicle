from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from api import models as api_models


class CustomUserCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = api_models.User
        fields = ("email", "username", "full_name")


class CustomUserChangeForm(UserChangeForm):
    class Meta(UserChangeForm.Meta):
        model = api_models.User
        fields = (
            "email",
            "username",
            "full_name",
            "password",
            "is_active",
            "is_staff",
            "is_superuser",
            "groups",
            "user_permissions",
        )


class UserAdmin(BaseUserAdmin):
    form = CustomUserChangeForm
    add_form = CustomUserCreationForm
    list_display = ("email", "username", "full_name", "is_staff", "is_active")
    search_fields = ("full_name", "username", "email")
    ordering = ("email",)
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal info", {"fields": ("username", "full_name", "first_name", "last_name")}),
        (
            "Permissions",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "username", "full_name", "password1", "password2"),
            },
        ),
    )


class ProfileAdmin(admin.ModelAdmin):
    search_fields = ["user__username", "user__email"]
    list_display = ["thumbnail", "get_username", "get_email", "full_name"]

    @admin.display(description="Username")
    def get_username(self, obj):
        return obj.user.username

    @admin.display(description="Email")
    def get_email(self, obj):
        return obj.user.email


class CategoryAdmin(admin.ModelAdmin):
    list_display = ["title"]


class PostAdmin(admin.ModelAdmin):
    list_display = ["title", "user", "category", "view_count"]

    def view_count(self, obj):
        return obj.views


class CommentAdmin(admin.ModelAdmin):
    list_display = ["post", "name", "email", "comment"]


class BookmarkAdmin(admin.ModelAdmin):
    list_display = ["user", "post"]


class NotificationAdmin(admin.ModelAdmin):
    list_display = ["user", "post", "type", "seen"]


class FeedbackAdmin(admin.ModelAdmin):
    list_display = ["email", "short_message", "date"]
    search_fields = ["email", "message"]
    readonly_fields = ["date"]

    @admin.display(description="Message")
    def short_message(self, obj):
        return obj.message[:80]


admin.site.register(api_models.User, UserAdmin)
admin.site.register(api_models.Profile, ProfileAdmin)
admin.site.register(api_models.Category, CategoryAdmin)
admin.site.register(api_models.Post, PostAdmin)
admin.site.register(api_models.Comment, CommentAdmin)
admin.site.register(api_models.Notification, NotificationAdmin)
admin.site.register(api_models.Bookmark, BookmarkAdmin)
admin.site.register(api_models.Feedback, FeedbackAdmin)
