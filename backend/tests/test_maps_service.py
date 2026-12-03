import unittest
from unittest.mock import Mock, patch

from app.services import maps_service


class ClinicCacheTests(unittest.TestCase):
    def setUp(self):
        maps_service.clear_clinic_cache()

    @staticmethod
    def response_with_clinic(name="Test Clinic"):
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {
            "elements": [
                {
                    "lat": -26.2041,
                    "lon": 28.0473,
                    "tags": {
                        "name": name,
                        "addr:street": "Main Road",
                        "addr:city": "Johannesburg",
                    },
                }
            ]
        }
        return response

    @patch("app.services.maps_service.requests.post")
    def test_reuses_cached_results_for_nearby_coordinates(self, post):
        post.return_value = self.response_with_clinic()

        first = maps_service.get_nearest_clinics(-26.2041, 28.0473)
        second = maps_service.get_nearest_clinics(-26.2042, 28.0474)

        self.assertEqual(first, second)
        self.assertEqual(post.call_count, 1)

    @patch("app.services.maps_service.requests.post")
    def test_returns_a_copy_of_cached_results(self, post):
        post.return_value = self.response_with_clinic()

        first = maps_service.get_nearest_clinics(-26.2041, 28.0473)
        first[0]["name"] = "Changed by caller"
        second = maps_service.get_nearest_clinics(-26.2041, 28.0473)

        self.assertEqual(second[0]["name"], "Test Clinic")

    @patch("app.services.maps_service.requests.post")
    def test_sets_a_network_timeout(self, post):
        post.return_value = self.response_with_clinic()

        maps_service.get_nearest_clinics(-26.2041, 28.0473)

        self.assertEqual(
            post.call_args.kwargs["timeout"],
            maps_service.CLINIC_REQUEST_TIMEOUT_SECONDS,
        )

    @patch("app.services.maps_service.requests.post")
    def test_does_not_cache_failed_requests(self, post):
        post.side_effect = [
            TimeoutError("network timeout"),
            self.response_with_clinic("Recovered Clinic"),
        ]

        first = maps_service.get_nearest_clinics(-26.2041, 28.0473)
        second = maps_service.get_nearest_clinics(-26.2041, 28.0473)

        self.assertEqual(first, [])
        self.assertEqual(second[0]["name"], "Recovered Clinic")
        self.assertEqual(post.call_count, 2)


if __name__ == "__main__":
    unittest.main()
