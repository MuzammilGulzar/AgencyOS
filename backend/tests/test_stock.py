from app.services.stock import provider, search_clips

print("Provider:", provider())
clips = search_clips("city traffic", portrait=True)
print("Results:", len(clips))
for c in clips[:3]:
    print({k: c[k] for k in ("id", "duration", "width", "height", "credit")})