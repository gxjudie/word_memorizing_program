import csv
import glob
import os
import sys

import pandas as pd
from google import genai

KEY_FILE = "API_gemini_key.txt"
DATA_FOLDER = "words"  # processed CSV
UPLOAD_FOLDER = "words_uploaded"  # raw Anki exports
CSV_NAME = "words.csv"
COLUMNS = ["reading", "kanji", "meaning", "tag"]
MODEL = "gemini-3.5-flash"


def load_api_key():
    """Read the API key from the key file and return it."""
    with open(KEY_FILE, encoding="utf-8") as f:
        return f.read().strip()


def anki_data_upload(folder=UPLOAD_FOLDER):
    """Convert the txt files exported from Anki into one DataFrame.

    Columns: reading, kanji, meaning, tag
    - Lines starting with '#' are Anki settings lines and are skipped.
    - Anki column order: 0 id, 1 kanji, 2 reading, 3 meaning.
    - tag is an integer assigned later by hand. It starts at 0.
    - For words without kanji, the kanji column holds the same value as reading.
    """
    frames = []
    for path in sorted(glob.glob(f"{folder}/*.txt")):
        df = pd.read_csv(
            path,
            sep="\t",
            header=None,
            comment="#",
            quoting=csv.QUOTE_NONE,
            dtype=str,
            keep_default_na=False,
        )
        df = df.iloc[:, [2, 1, 3]]
        df.columns = ["reading", "kanji", "meaning"]
        df["tag"] = 0
        frames.append(df)
    return pd.concat(frames, ignore_index=True)


def build_words_csv(upload_folder=UPLOAD_FOLDER, data_folder=DATA_FOLDER):
    """Pipeline: Anki txt files -> our format -> merged into words/words.csv.

    Rows already in the CSV are kept. A new row is dropped when its
    (reading, kanji) pair already exists.
    """
    new = anki_data_upload(upload_folder)
    path = os.path.join(data_folder, CSV_NAME)

    if os.path.exists(path):
        old = read_words_csv(path)
        merged = pd.concat([old, new], ignore_index=True)
    else:
        os.makedirs(data_folder, exist_ok=True)
        merged = new

    merged = merged.drop_duplicates(subset=["reading", "kanji"], keep="first")
    merged.to_csv(path, index=False, encoding="utf-8")
    return merged


def read_words_csv(path):
    """Read a words CSV. Text columns stay strings, tag is an integer."""
    return pd.read_csv(
        path,
        dtype={"reading": str, "kanji": str, "meaning": str, "tag": int},
        keep_default_na=False,
    )


def load_words(folder=DATA_FOLDER):
    """Load words/words.csv into a DataFrame."""
    return read_words_csv(os.path.join(folder, CSV_NAME))


def get_example(kanji, reading, meaning):
    """Ask Gemini for an example sentence and return it as text. (Does not print.)"""
    client = genai.Client(api_key=load_api_key())
    prompt = (
        f"일본어 단어: {kanji} ({reading}), 뜻: {meaning}\n"
        "이 단어를 사용한 자연스러운 일본어 예문을 1개 만들어줘.\n"
        "형식:\n"
        "일본어: (예문)\n"
        "읽기: (히라가나)\n"
        "한국어: (번역)"
    )
    print("생성 중...")
    response = client.models.generate_content(model=MODEL, contents=prompt)
    return response.text


def main():
    words = load_words()
    if words.empty:
        print("No words yet. Put Anki exports in words_uploaded/ and run: main.py build")
        return
    print(f"Loaded {len(words)} words. Enter: next word / q: quit")

    while True:
        if input("> ").strip().lower() == "q":
            break
        row = words.sample(1).iloc[0]
        print(f"\n{row['kanji']} ({row['reading']}) : {row['meaning']}  [tag {row['tag']}]")
        print(get_example(row["kanji"], row["reading"], row["meaning"]))
        print()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        result = build_words_csv()
        print(f"Saved {len(result)} words to {DATA_FOLDER}/{CSV_NAME}")
    else:
        main()
