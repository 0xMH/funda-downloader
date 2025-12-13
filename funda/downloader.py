"""Media downloader for Funda listing files."""

from collections.abc import Callable
from pathlib import Path

from curl_cffi import requests

from funda.models import (
    DownloadedFile,
    DownloadResult,
    MediaCategory,
)


class MediaDownloader:
    """Downloads media files from Funda listings."""

    BASE_URL = "https://cloud.funda.nl/valentina_media"
    DEFAULT_RETRIES = 3
    DEFAULT_TIMEOUT = 30
    MIN_FILE_SIZE = 1000  # Minimum file size in bytes to consider valid

    # URL patterns to try for each media ID
    URL_PATTERNS = [
        "{base}/{id}.jpg?options=width=2160",
        "{base}/{id}.jpg",
        "{base}/{id}.png",
        "{base}/{id}.pdf",
    ]

    def __init__(
        self,
        session: requests.Session,
        retries: int = DEFAULT_RETRIES,
        timeout: int = DEFAULT_TIMEOUT,
    ):
        """
        Initialize the media downloader.

        Args:
            session: A curl_cffi session to use for requests.
            retries: Number of retry attempts for failed downloads.
            timeout: Request timeout in seconds.
        """
        self.session = session
        self.retries = retries
        self.timeout = timeout

    @staticmethod
    def categorize_file(content_type: str) -> tuple[MediaCategory, str]:
        """
        Determine the category and extension of a file.

        Args:
            content_type: The Content-Type header value.

        Returns:
            A tuple of (category, extension).
        """
        if "pdf" in content_type:
            return MediaCategory.FLOORPLAN, ".pdf"
        elif "png" in content_type:
            return MediaCategory.DOCUMENT, ".png"
        elif "webp" in content_type:
            return MediaCategory.PHOTO, ".webp"
        return MediaCategory.PHOTO, ".jpg"

    def _build_urls(self, media_id: str) -> list[str]:
        """Build a list of URLs to try for a media ID."""
        return [
            pattern.format(base=self.BASE_URL, id=media_id)
            for pattern in self.URL_PATTERNS
        ]

    def _download_single(
        self, media_id: str, output_dir: Path, index: int
    ) -> DownloadedFile | None:
        """
        Download a single media file.

        Args:
            media_id: The media ID to download.
            output_dir: Directory to save the file.
            index: The file index for naming.

        Returns:
            DownloadedFile if successful, None if all attempts failed.
        """
        urls = self._build_urls(media_id)

        for attempt in range(self.retries):
            for url in urls:
                try:
                    response = self.session.get(url, timeout=self.timeout)
                    if response.status_code == 200 and len(response.content) > self.MIN_FILE_SIZE:
                        content_type = response.headers.get("Content-Type", "")
                        category, ext = self.categorize_file(content_type)

                        # Create descriptive filename
                        id_part = media_id.replace("/", "_")
                        filename = f"{index:03d}_{id_part}{ext}"
                        filepath = output_dir / filename

                        filepath.write_bytes(response.content)

                        return DownloadedFile(
                            filepath=str(filepath),
                            media_id=media_id,
                            category=category,
                            size_bytes=len(response.content),
                        )
                except requests.RequestException:
                    continue

        return None

    def download_all(
        self,
        media_ids: list[str],
        output_dir: str | Path,
        progress_callback: Callable[[int, int, str, float], None] | None = None,
    ) -> DownloadResult:
        """
        Download all media files to the specified directory.

        Args:
            media_ids: List of media IDs to download.
            output_dir: Directory to save files.
            progress_callback: Optional callback function(current, total, filename, size_kb).

        Returns:
            DownloadResult with statistics and file information.
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        result = DownloadResult(output_dir=str(output_path))
        sorted_ids = sorted(media_ids)
        total = len(sorted_ids)

        for i, media_id in enumerate(sorted_ids, 1):
            downloaded = self._download_single(media_id, output_path, i)

            if downloaded:
                result.downloaded_files.append(downloaded)

                # Update stats
                if downloaded.category == MediaCategory.PHOTO:
                    result.stats.photos += 1
                elif downloaded.category == MediaCategory.FLOORPLAN:
                    result.stats.floorplans += 1
                else:
                    result.stats.documents += 1

                if progress_callback:
                    progress_callback(
                        i,
                        total,
                        Path(downloaded.filepath).name,
                        downloaded.size_bytes / 1024,
                    )
            else:
                result.failed_ids.append(media_id)
                if progress_callback:
                    progress_callback(i, total, f"Failed: {media_id}", 0)

        return result
