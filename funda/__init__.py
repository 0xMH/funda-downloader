"""
Funda Property Media Downloader

A Python package for downloading media and extracting information from Funda property listings.
"""

from funda.client import FundaClient
from funda.downloader import MediaDownloader
from funda.models import ListingInfo, DownloadResult

__version__ = "1.0.0"
__all__ = [
    "FundaClient",
    "MediaDownloader",
    "ListingInfo",
    "DownloadResult",
]
