from .models import RepairBooking

def admin_stats(request):
    """Inject pending booking count into every admin template context."""
    if request.user.is_authenticated and (request.user.is_staff or request.user.is_superuser):
        return {'nav_pending_count': RepairBooking.objects.filter(status='Pending').count()}
    return {}
