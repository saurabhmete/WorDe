"""Run once after pip install -r requirements.txt to download NLTK data."""
import nltk

for pkg in ("wordnet", "omw-1.4"):
    print(f"Downloading NLTK package: {pkg}")
    nltk.download(pkg)

print("\nSetup complete! Now run: python main.py")
