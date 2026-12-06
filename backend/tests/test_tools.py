from app.tools import gather_sources

text = gather_sources("convolutional neural network")
print(text[:1500])
print("\nTotal characters:", len(text))