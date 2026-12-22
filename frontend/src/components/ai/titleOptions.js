export const TITLE_TONE_OPTIONS = [
  { value: "professional", label: "Professional" },
  { value: "creative", label: "Creative" },
  { value: "informative", label: "Informative" },
  { value: "academic", label: "Academic" },
  { value: "conversational", label: "Conversational" },
  { value: "seo", label: "SEO-friendly" },
  { value: "question", label: "Question-based" },
  { value: "short", label: "Short and descriptive" },
];

export const TITLE_TONE_LABELS = Object.fromEntries(
  TITLE_TONE_OPTIONS.map((option) => [option.value, option.label]),
);

export const TITLE_LANGUAGE_OPTIONS = [
  { value: "en", label: "English" },
  { value: "es", label: "Spanish" },
  { value: "fr", label: "French" },
  { value: "de", label: "German" },
  { value: "pt", label: "Portuguese" },
  { value: "it", label: "Italian" },
  { value: "nl", label: "Dutch" },
  { value: "hi", label: "Hindi" },
  { value: "ur", label: "Urdu" },
  { value: "ar", label: "Arabic" },
  { value: "zh", label: "Chinese" },
  { value: "ja", label: "Japanese" },
  { value: "ko", label: "Korean" },
  { value: "ru", label: "Russian" },
  { value: "tr", label: "Turkish" },
  { value: "id", label: "Indonesian" },
  { value: "vi", label: "Vietnamese" },
  { value: "bn", label: "Bengali" },
];
