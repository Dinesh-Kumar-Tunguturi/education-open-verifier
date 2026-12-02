from rest_framework.routers import DefaultRouter

from discovery.views import DiscoveredFormViewSet, UniversityViewSet

router = DefaultRouter()
router.register(r"universities", UniversityViewSet, basename="university")
router.register(r"discovered-forms", DiscoveredFormViewSet, basename="discovered-form")

urlpatterns = router.urls
