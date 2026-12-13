
import requests
import os
from pathlib import Path
from packaging.version import Version, InvalidVersion

# GitHub configuration
GITHUB_OWNER = "Tavanafzar"
GITHUB_REPO = "Rasa"

# Current application version
CURRENT_VERSION = "1.0.0"

API_URL = (
    f"https://api.github.com/repos/"
    f"{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"
)


def check_for_updates():
    """Check GitHub for the latest application release."""

    try:
        response = requests.get(
            API_URL,
            timeout=15,
            headers={"Accept": "application/vnd.github+json"}
        )

        if response.status_code == 404:
            print("هنوز هیچ آپدیتی منتشر نشده است.")
            return None

        response.raise_for_status()

        release = response.json()

        latest_version = release["tag_name"].lstrip("v")

        if Version(latest_version) <= Version(CURRENT_VERSION):
            print("شما به‌روز هستید!")
            return None

        # Find Windows installer
        assets = release.get("assets", [])

        installer = next(
            (
                asset for asset in assets
                if asset["name"].lower().endswith(".exe")
            ),
            None
        )

        if installer is None:
            print("نسخه جدید وجود دارد، اما فایل نصب پیدا نشد.")
            return None

        print(f"نسخه فعلی: {CURRENT_VERSION}")
        print(f"نسخه جدید: {latest_version}")
        print(f"حجم فایل: {installer['size'] / 1024 / 1024:.2f} MB")

        download = input("آیا می‌خواهید آپدیت را دانلود کنید؟ (y/n): ")

        if download.lower() != "y":
            print("دانلود لغو شد.")
            return None

        return download_update(installer)

    except requests.RequestException as error:
        print(f"خطا در اتصال به GitHub: {error}")
        return None

    except (InvalidVersion, KeyError, ValueError) as error:
        print(f"خطا در اطلاعات نسخه: {error}")
        return None


def download_update(asset):
    """Download the update with progress reporting."""

    download_url = asset["browser_download_url"]
    filename = Path(asset["name"])
    destination = Path.home() / "Downloads" / filename

    destination.parent.mkdir(parents=True, exist_ok=True)

    try:
        response = requests.get(
            download_url,
            stream=True,
            timeout=(15, 60)
        )
        response.raise_for_status()

        total_size = int(
            response.headers.get("Content-Length", asset["size"])
        )

        downloaded = 0

        with open(destination, "wb") as file:
            for chunk in response.iter_content(1024 * 1024):
                if chunk:
                    file.write(chunk)
                    downloaded += len(chunk)

                    if total_size:
                        progress = downloaded / total_size * 100
                        print(
                            f"\rDownloading: {progress:.1f}%",
                            end=""
                        )

        print(f"\nدانلود کامل شد: {destination}")
        os.startfile(destination)
        return destination

    except requests.RequestException as error:
        if destination.exists():
            destination.unlink()

        print(f"\nخطا در دانلود: {error}")
        return None

if __name__ == "__main__":
    check_for_updates()
