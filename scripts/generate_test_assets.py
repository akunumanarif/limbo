import subprocess
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "sample_assets"
OUT.mkdir(exist_ok=True)


def run(args: list[str]) -> None:
    subprocess.run(args, check=True)


def main() -> None:
    run([
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "anoisesrc=color=brown:sample_rate=48000:amplitude=0.25",
        "-t",
        "20",
        str(OUT / "brown_noise_20s.wav"),
    ])
    run([
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "color=c=0x111317:s=1920x1080",
        "-frames:v",
        "1",
        str(OUT / "dark_background.jpg"),
    ])
    print(f"Generated test assets in {OUT}")


if __name__ == "__main__":
    main()
