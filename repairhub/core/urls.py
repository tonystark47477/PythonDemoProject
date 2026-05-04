from django.urls import path
from . import views

urlpatterns = [
    # Public
    path('',          views.home,          name='home'),
    path('register/', views.register_view, name='register'),
    path('login/',    views.login_view,    name='login'),
    path('logout/',   views.logout_view,   name='logout'),
    path('packages/', views.package_list,  name='package_list'),

    # User
    path('book/<int:package_id>/',    views.book_package,   name='book_package'),
    path('dashboard/',                views.dashboard,       name='dashboard'),
    path('booking/<int:booking_id>/', views.booking_detail,  name='booking_detail'),
    path('cancel/<int:booking_id>/',  views.cancel_booking,  name='cancel_booking'),

    # Admin panel pages
    path('admin-panel/',                        views.admin_dashboard,       name='admin_dashboard'),
    path('admin-panel/bookings/',               views.admin_bookings,        name='admin_bookings'),
    path('admin-panel/bookings/<int:booking_id>/', views.admin_booking_detail, name='admin_booking_detail'),
    path('admin-panel/users/',                  views.admin_users,           name='admin_users'),
    path('admin-panel/packages/',               views.admin_packages,        name='admin_packages'),

    # Admin POST actions
    path('admin-panel/update-booking/',         views.admin_update_booking,  name='admin_update_booking'),
    path('admin-panel/update-payment/',         views.admin_update_payment,  name='admin_update_payment'),
    path('admin-panel/add-note/<int:booking_id>/', views.admin_add_note,     name='admin_add_note'),
    path('admin-panel/add-package/',            views.admin_add_package,     name='admin_add_package'),
    path('admin-panel/edit-package/',           views.admin_edit_package,    name='admin_edit_package'),
    path('admin-panel/delete-package/',         views.admin_delete_package,  name='admin_delete_package'),
    path('admin-panel/toggle-staff/',           views.admin_toggle_staff,    name='admin_toggle_staff'),
    path('admin-panel/toggle-superuser/',       views.admin_toggle_superuser,name='admin_toggle_superuser'),
]
