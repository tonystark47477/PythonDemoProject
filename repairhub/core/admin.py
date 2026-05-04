from django.contrib import admin
from .models import RepairPackage, RepairBooking, BookingNote

admin.site.site_header  = "RepairHub Administration"
admin.site.site_title   = "RepairHub Admin"
admin.site.index_title  = "Welcome to RepairHub Admin"


@admin.register(RepairPackage)
class RepairPackageAdmin(admin.ModelAdmin):
    list_display  = ['name', 'device_type', 'price', 'estimated_days']
    list_filter   = ['device_type']
    search_fields = ['name', 'description']
    ordering      = ['device_type', 'price']


@admin.register(RepairBooking)
class RepairBookingAdmin(admin.ModelAdmin):
    list_display   = ['id', 'user', 'package', 'device_model', 'phone_number', 'status', 'payment_status', 'preferred_date', 'created_at']
    list_filter    = ['status', 'payment_status', 'package__device_type', 'preferred_date']
    search_fields  = ['user__username', 'user__email', 'device_model', 'phone_number', 'address']
    ordering       = ['-created_at']
    readonly_fields= ['created_at', 'updated_at']
    list_editable  = ['status', 'payment_status']


@admin.register(BookingNote)
class BookingNoteAdmin(admin.ModelAdmin):
    list_display  = ['booking', 'author', 'created_at']
    search_fields = ['note', 'author__username']
    ordering      = ['-created_at']
