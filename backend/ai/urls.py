from django.urls import path

from ai import views

app_name = "ai"

urlpatterns = [
    path("health/", views.AIHealthView.as_view(), name="ai-health"),
    path("capabilities/", views.CapabilitiesView.as_view(), name="capabilities"),
    path("usage/", views.UsageView.as_view(), name="usage"),
    path("generate/title/", views.TitleGenerationView.as_view(), name="generate-title"),
    path("generate/phrase/", views.PhraseGenerationView.as_view(), name="generate-phrase"),
    path("writing/rewrite/", views.WritingRewriteView.as_view(), name="writing-rewrite"),
    path("writing/continue/", views.WritingContinueView.as_view(), name="writing-continue"),
    path("writing/expand/", views.WritingExpandView.as_view(), name="writing-expand"),
    path("writing/shorten/", views.WritingShortenView.as_view(), name="writing-shorten"),
    path("writing/grammar/", views.WritingGrammarView.as_view(), name="writing-grammar"),
    path("writing/tone/", views.WritingToneView.as_view(), name="writing-tone"),
    path("generate/image/", views.ImageGenerationView.as_view(), name="generate-image"),
    path("jobs/<uuid:job_id>/", views.ImageJobDetailView.as_view(), name="image-job-detail"),
    path("images/<int:image_id>/accept/", views.ImageAcceptView.as_view(), name="image-accept"),
    path("images/<int:image_id>/file/", views.ImageFileView.as_view(), name="image-file"),
    path("images/<int:image_id>/", views.ImageDeleteView.as_view(), name="image-delete"),
]
