from django.db import models
from django.contrib.auth.models import User


class RepairPackage(models.Model):
    DEVICE_CHOICES = [
        ('Laptop', 'Laptop'),
        ('Mobile', 'Mobile'),
        ('Tablet', 'Tablet'),
    ]
    device_type    = models.CharField(max_length=20, choices=DEVICE_CHOICES)
    name           = models.CharField(max_length=100)
    description    = models.TextField()
    price          = models.DecimalField(max_digits=8, decimal_places=2)
    estimated_days = models.IntegerField()

    def __str__(self):
        return f"{self.name} ({self.device_type})"

    class Meta:
        ordering = ['device_type', 'price']


class RepairBooking(models.Model):
    STATUS_CHOICES = [
        ('Pending',          'Pending'),
        ('Pickup Scheduled', 'Pickup Scheduled'),
        ('In Progress',      'In Progress'),
        ('Completed',        'Completed'),
        ('Cancelled',        'Cancelled'),
    ]
    PAYMENT_STATUS_CHOICES = [
        ('Pending',  'Pending'),
        ('Paid',     'Paid'),
        ('Refunded', 'Refunded'),
        ('Waived',   'Waived'),
    ]

    user             = models.ForeignKey(User, on_delete=models.CASCADE)
    package          = models.ForeignKey(RepairPackage, on_delete=models.PROTECT)
    device_model     = models.CharField(max_length=100)
    issue_description= models.TextField()
    address          = models.TextField()
    phone_number     = models.CharField(max_length=15, blank=True, default='')
    preferred_date   = models.DateField()
    status           = models.CharField(max_length=30, choices=STATUS_CHOICES,         default='Pending')
    payment_status   = models.CharField(max_length=20, choices=PAYMENT_STATUS_CHOICES, default='Pending')
    created_at       = models.DateTimeField(auto_now_add=True)
    updated_at       = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"#{self.id} — {self.user.username} — {self.package.name} ({self.status})"

    class Meta:
        ordering = ['-created_at']


class BookingNote(models.Model):
    """Admin notes attached to a booking — internal use only."""
    booking    = models.ForeignKey(RepairBooking, on_delete=models.CASCADE, related_name='notes')
    author     = models.ForeignKey(User, on_delete=models.CASCADE)
    note       = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Note on #{self.booking.id} by {self.author.username}"

    class Meta:
        ordering = ['-created_at']
