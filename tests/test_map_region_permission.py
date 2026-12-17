"""The offline region selector has a different permission scope from live sharing."""
from pathlib import Path
import re


JAVA = Path(__file__).resolve().parents[1] / "app/src/main/java/org/meshchat/family/preview"


def test_region_picker_only_requests_approximate_location():
    activity = (JAVA / "MainActivity.java").read_text()
    requests = re.findall(
        r"requestPermissions\(new String\[\]\{([^{}]+)\},\s*MAP_LOCATION_PERMISSION\)",
        activity,
    )
    assert [request.strip() for request in requests] == ["android.Manifest.permission.ACCESS_COARSE_LOCATION"]
    download = (JAVA / "FamilyMapDownload.java").read_text()
    assert "ACCESS_COARSE_LOCATION" in download
    assert "ACCESS_FINE_LOCATION" not in download


def test_guardian_authorized_sharing_still_offers_precise_location():
    activity = (JAVA / "MainActivity.java").read_text()
    sharing = activity.split("void requestLocation(String token)", 1)[1].split("@JavascriptInterface", 1)[0]
    assert sharing.index("authorize_location") < sharing.index("requestPermissions(")
    assert "ACCESS_FINE_LOCATION" in sharing and "ACCESS_COARSE_LOCATION" in sharing
