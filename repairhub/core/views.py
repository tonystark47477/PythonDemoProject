import time
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.paginator import Paginator
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.db.models import Sum, Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .models import RepairBooking, RepairPackage, BookingNote


# ── Helpers ───────────────────────────────────────────────────────────────────

def staff_required(fn):
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        if not (request.user.is_staff or request.user.is_superuser):
            messages.error(request, "You don't have permission to access that page.")
            return redirect('home')
        return fn(request, *args, **kwargs)
    wrapper.__name__ = fn.__name__
    return wrapper


def _safe_next(request):
    """Return next URL only if it's a safe relative path."""
    nxt = request.GET.get('next', '')
    if nxt and nxt.startswith('/') and not nxt.startswith('//'):
        return nxt
    return None


# ── Public views ──────────────────────────────────────────────────────────────

def home(request):
    context = {
        'total_completed': RepairBooking.objects.filter(status='Completed').count(),
        'total_packages':  RepairPackage.objects.count(),
    }
    return render(request, 'home.html', context)


def register_view(request):
    if request.method == 'POST':
        username         = request.POST.get('username', '').strip()
        email            = request.POST.get('email', '').strip()
        password         = request.POST.get('password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not username or not email or not password:
            messages.error(request, "All fields are required.")
            return redirect('register')
        if len(username) < 3:
            messages.error(request, "Username must be at least 3 characters.")
            return redirect('register')
        if len(password) < 8:
            messages.error(request, "Password must be at least 8 characters.")
            return redirect('register')
        if password != confirm_password:
            messages.error(request, "Passwords do not match.")
            return redirect('register')
        try:
            validate_email(email)
        except ValidationError:
            messages.error(request, "Please enter a valid email address.")
            return redirect('register')
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already taken.")
            return redirect('register')
        if User.objects.filter(email=email).exists():
            messages.error(request, "An account with this email already exists.")
            return redirect('register')

        User.objects.create_user(username=username, email=email, password=password)
        messages.success(request, "Account created successfully. Please log in.")
        return redirect('login')

    return render(request, 'register.html')


def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_staff or request.user.is_superuser:
            return redirect('admin_dashboard')
        return redirect('dashboard')

    if request.method == 'POST':
        # ── Rate limiting (session-based, no extra packages) ──────────────────
        attempts     = request.session.get('login_attempts', 0)
        last_attempt = request.session.get('last_login_attempt', 0)

        if attempts >= 5 and (time.time() - last_attempt) < 900:
            remaining = int((900 - (time.time() - last_attempt)) / 60) + 1
            messages.error(request, f"Too many failed attempts. Try again in {remaining} minute(s).")
            return render(request, 'login.html')

        if (time.time() - last_attempt) >= 900:
            request.session['login_attempts'] = 0

        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        if not username or not password:
            messages.error(request, "Both fields are required.")
            return redirect('login')

        user = authenticate(request, username=username, password=password)
        if user is not None:
            request.session['login_attempts'] = 0
            login(request, user)
            messages.success(request, f"Welcome back, {user.username}!")
            nxt = _safe_next(request)
            if nxt:
                return redirect(nxt)
            elif user.is_staff or user.is_superuser:
                return redirect('admin_dashboard')
            else:
                return redirect('dashboard')
        else:
            request.session['login_attempts'] = attempts + 1
            request.session['last_login_attempt'] = time.time()
            messages.error(request, "Invalid username or password.")
            return redirect('login')

    return render(request, 'login.html')


@require_POST
def logout_view(request):
    logout(request)
    messages.success(request, "You have been logged out.")
    return redirect('home')


def package_list(request):
    device_filter = request.GET.get('type', '')
    packages = RepairPackage.objects.all()
    if device_filter in ['Laptop', 'Mobile', 'Tablet']:
        packages = packages.filter(device_type=device_filter)
    return render(request, 'package_list.html', {
        'packages': packages,
        'device_filter': device_filter,
        'device_types': ['Laptop', 'Mobile', 'Tablet'],
    })


# ── User views ────────────────────────────────────────────────────────────────

@login_required
def dashboard(request):
    bookings = RepairBooking.objects.filter(user=request.user)
    return render(request, 'dashboard.html', {
        'bookings':        bookings,
        'pending_count':   bookings.filter(status='Pending').count(),
        'completed_count': bookings.filter(status='Completed').count(),
        'inprogress_count':bookings.filter(status='In Progress').count(),
    })


@login_required
def book_package(request, package_id):
    package  = get_object_or_404(RepairPackage, id=package_id)
    today    = date.today()
    min_date = today + timedelta(days=1)
    max_date = today + timedelta(days=30)

    if request.method == 'POST':
        device_model      = request.POST.get('device_model', '').strip()
        issue_description = request.POST.get('issue_description', '').strip()
        address           = request.POST.get('address', '').strip()
        phone_number      = request.POST.get('phone_number', '').strip()
        preferred_date_str= request.POST.get('preferred_date', '')

        if not device_model or not issue_description or not address or not preferred_date_str:
            messages.error(request, "All required fields must be filled in.")
            return redirect('book_package', package_id=package.id)

        try:
            preferred_date = date.fromisoformat(preferred_date_str)
        except (ValueError, TypeError):
            messages.error(request, "Please select a valid date.")
            return redirect('book_package', package_id=package.id)

        if preferred_date < min_date:
            messages.error(request, "Preferred date must be at least tomorrow.")
            return redirect('book_package', package_id=package.id)
        if preferred_date > max_date:
            messages.error(request, "Preferred date cannot be more than 30 days away.")
            return redirect('book_package', package_id=package.id)

        # ── Duplicate booking protection ──────────────────────────────────────
        existing = RepairBooking.objects.filter(
            user=request.user, package=package,
            status__in=['Pending', 'Pickup Scheduled', 'In Progress']
        ).first()
        if existing:
            messages.error(request, f"You already have an active booking for this package (Booking #{existing.id}).")
            return redirect('dashboard')

        RepairBooking.objects.create(
            user=request.user, package=package,
            device_model=device_model, issue_description=issue_description,
            address=address, phone_number=phone_number,
            preferred_date=preferred_date, status='Pending',
        )
        messages.success(request, "Your repair booking has been submitted successfully!")
        return redirect('dashboard')

    return render(request, 'book_package.html', {
        'package': package, 'today': today, 'min_date': min_date, 'max_date': max_date,
    })


@login_required
def booking_detail(request, booking_id):
    booking = get_object_or_404(RepairBooking, id=booking_id, user=request.user)
    return render(request, 'booking_detail.html', {'booking': booking})


@login_required
@require_POST
def cancel_booking(request, booking_id):
    booking = get_object_or_404(RepairBooking, id=booking_id, user=request.user)
    if booking.status == 'Pending':
        booking.status = 'Cancelled'
        booking.save()
        messages.success(request, "Booking cancelled successfully.")
    else:
        messages.error(request, "Only pending bookings can be cancelled.")
    return redirect('dashboard')


# ── Admin views ───────────────────────────────────────────────────────────────

@staff_required
def admin_dashboard(request):
    all_bookings = RepairBooking.objects.select_related('user', 'package')
    revenue      = RepairBooking.objects.filter(
        status='Completed', payment_status='Paid'
    ).aggregate(total=Sum('package__price'))['total'] or 0

    context = {
        'total_users':    User.objects.count(),
        'total_bookings': all_bookings.count(),
        'total_revenue':  revenue,
        'pending_count':  all_bookings.filter(status='Pending').count(),
        'inprogress_count': all_bookings.filter(status='In Progress').count(),
        'completed_count':  all_bookings.filter(status='Completed').count(),
        'cancelled_count':  all_bookings.filter(status='Cancelled').count(),
        'recent_bookings':  all_bookings.order_by('-created_at')[:8],
        'top_packages': RepairPackage.objects.annotate(
            bcount=Count('repairbooking')
        ).order_by('-bcount')[:4],
        'all_packages': RepairPackage.objects.all(),
        'recent_users': User.objects.filter(
            repairbooking__isnull=False
        ).distinct().order_by('-repairbooking__created_at')[:8],
        'nav_pending_count': all_bookings.filter(status='Pending').count(),
    }
    return render(request, 'admin_dashboard.html', context)


@staff_required
def admin_bookings(request):
    qs = RepairBooking.objects.select_related('user', 'package').order_by('-created_at')

    search        = request.GET.get('q', '').strip()
    status_filter = request.GET.get('status', '')
    device_filter = request.GET.get('device', '')

    if search:
        qs = qs.filter(
            Q(user__username__icontains=search) |
            Q(device_model__icontains=search)   |
            Q(phone_number__icontains=search)   |
            Q(user__email__icontains=search)
        )
    if status_filter:
        qs = qs.filter(status=status_filter)
    if device_filter:
        qs = qs.filter(package__device_type=device_filter)

    paginator = Paginator(qs, 15)
    page      = request.GET.get('page', 1)
    bookings  = paginator.get_page(page)

    return render(request, 'admin_bookings.html', {
        'bookings':       bookings,
        'search':         search,
        'status_filter':  status_filter,
        'device_filter':  device_filter,
        'status_choices': RepairBooking.STATUS_CHOICES,
        'total_count':    qs.count(),
        'nav_pending_count': RepairBooking.objects.filter(status='Pending').count(),
    })


@staff_required
def admin_booking_detail(request, booking_id):
    booking = get_object_or_404(RepairBooking, id=booking_id)
    notes   = booking.notes.select_related('author').all()
    return render(request, 'admin_booking_detail.html', {
        'booking':         booking,
        'notes':           notes,
        'status_choices':  RepairBooking.STATUS_CHOICES,
        'payment_choices': RepairBooking.PAYMENT_STATUS_CHOICES,
    })


@staff_required
def admin_users(request):
    users = User.objects.annotate(
        booking_count=Count('repairbooking')
    ).order_by('-date_joined')
    return render(request, 'admin_users.html', {
        'users':       users,
        'total_users': users.count(),
        'nav_pending_count': RepairBooking.objects.filter(status='Pending').count(),
    })


@staff_required
def admin_packages(request):
    packages = RepairPackage.objects.annotate(
        booking_count=Count('repairbooking')
    ).order_by('device_type', 'price')
    return render(request, 'admin_packages.html', {'packages': packages, 'nav_pending_count': RepairBooking.objects.filter(status='Pending').count()})


# ── Admin POST actions ────────────────────────────────────────────────────────

@staff_required
@require_POST
def admin_update_booking(request):
    booking_id  = request.POST.get('booking_id')
    new_status  = request.POST.get('new_status')
    redirect_to = request.POST.get('redirect_to', 'list')

    valid = [s[0] for s in RepairBooking.STATUS_CHOICES]
    if new_status not in valid:
        messages.error(request, "Invalid status.")
        return redirect('admin_bookings')

    booking = get_object_or_404(RepairBooking, id=booking_id)
    booking.status = new_status
    booking.save()
    messages.success(request, f"Booking #{booking_id} status updated to '{new_status}'.")

    if redirect_to == 'detail':
        return redirect('admin_booking_detail', booking_id=booking_id)
    return redirect('admin_bookings')


@staff_required
@require_POST
def admin_update_payment(request):
    booking_id  = request.POST.get('booking_id')
    new_payment = request.POST.get('new_payment')
    redirect_to = request.POST.get('redirect_to', 'list')

    valid = [p[0] for p in RepairBooking.PAYMENT_STATUS_CHOICES]
    if new_payment not in valid:
        messages.error(request, "Invalid payment status.")
        return redirect('admin_bookings')

    booking = get_object_or_404(RepairBooking, id=booking_id)
    booking.payment_status = new_payment
    booking.save()
    messages.success(request, f"Booking #{booking_id} payment updated to '{new_payment}'.")

    if redirect_to == 'detail':
        return redirect('admin_booking_detail', booking_id=booking_id)
    return redirect('admin_bookings')


@staff_required
@require_POST
def admin_add_note(request, booking_id):
    booking   = get_object_or_404(RepairBooking, id=booking_id)
    note_text = request.POST.get('note', '').strip()
    if note_text:
        BookingNote.objects.create(booking=booking, author=request.user, note=note_text)
        messages.success(request, "Note added.")
    else:
        messages.error(request, "Note cannot be empty.")
    return redirect('admin_booking_detail', booking_id=booking_id)


@staff_required
@require_POST
def admin_add_package(request):
    name           = request.POST.get('name', '').strip()
    device_type    = request.POST.get('device_type', '').strip()
    description    = request.POST.get('description', '').strip()
    price_str      = request.POST.get('price', '').strip()
    est_days_str   = request.POST.get('estimated_days', '').strip()

    if not all([name, device_type, description, price_str, est_days_str]):
        messages.error(request, "All package fields are required.")
        return redirect('admin_packages')
    if device_type not in ['Laptop', 'Mobile', 'Tablet']:
        messages.error(request, "Invalid device type.")
        return redirect('admin_packages')
    try:
        price          = float(price_str)
        estimated_days = int(est_days_str)
        if price <= 0 or estimated_days <= 0:
            raise ValueError
    except ValueError:
        messages.error(request, "Price and estimated days must be positive numbers.")
        return redirect('admin_packages')

    RepairPackage.objects.create(
        name=name, device_type=device_type, description=description,
        price=price, estimated_days=estimated_days,
    )
    messages.success(request, f"Package '{name}' created successfully.")
    return redirect('admin_packages')


@staff_required
@require_POST
def admin_delete_package(request):
    package = get_object_or_404(RepairPackage, id=request.POST.get('package_id'))
    try:
        name = package.name
        package.delete()
        messages.success(request, f"Package '{name}' deleted.")
    except Exception:
        messages.error(request, "Cannot delete — this package has existing bookings.")
    return redirect('admin_packages')


@staff_required
@require_POST
def admin_edit_package(request):
    package = get_object_or_404(RepairPackage, id=request.POST.get('package_id'))
    name           = request.POST.get('name', '').strip()
    device_type    = request.POST.get('device_type', '').strip()
    description    = request.POST.get('description', '').strip()
    price_str      = request.POST.get('price', '').strip()
    est_days_str   = request.POST.get('estimated_days', '').strip()

    if not all([name, device_type, description, price_str, est_days_str]):
        messages.error(request, "All package fields are required.")
        return redirect('admin_packages')
    if device_type not in ['Laptop', 'Mobile', 'Tablet']:
        messages.error(request, "Invalid device type.")
        return redirect('admin_packages')
    try:
        price          = float(price_str)
        estimated_days = int(est_days_str)
        if price <= 0 or estimated_days <= 0:
            raise ValueError
    except ValueError:
        messages.error(request, "Price and estimated days must be positive numbers.")
        return redirect('admin_packages')

    package.name = name
    package.device_type = device_type
    package.description = description
    package.price = price
    package.estimated_days = estimated_days
    package.save()
    messages.success(request, f"Package '{name}' updated successfully.")
    return redirect('admin_packages')


@staff_required
@require_POST
def admin_toggle_staff(request):
    user = get_object_or_404(User, id=request.POST.get('user_id'))
    if user == request.user:
        messages.error(request, "You cannot change your own role.")
        return redirect('admin_users')
    user.is_staff = not user.is_staff
    user.save()
    role = "Staff" if user.is_staff else "User"
    messages.success(request, f"{user.username} is now {role}.")
    return redirect('admin_users')


@staff_required
@require_POST
def admin_toggle_superuser(request):
    user = get_object_or_404(User, id=request.POST.get('user_id'))
    if user == request.user:
        messages.error(request, "You cannot change your own superuser status.")
        return redirect('admin_users')
    user.is_superuser = not user.is_superuser
    user.save()
    role = "Superuser" if user.is_superuser else "User"
    messages.success(request, f"{user.username} is now {role}.")
    return redirect('admin_users')
