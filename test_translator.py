from translator import translate_text

try:
    result = translate_text(
        text="Hello, how are you?",
        source_lang="English",
        target_lang="Persian",
    )
    print("Translation successful:")
    print(result)
except Exception as error:
    print("Translation failed:")
    print(error)