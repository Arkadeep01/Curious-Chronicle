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
]
