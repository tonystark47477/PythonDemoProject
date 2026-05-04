from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    """
    Adds:
      - phone_number to RepairBooking
      - updated_at to RepairBooking
      - Refunded and Waived to payment_status choices
      - Changes package FK from CASCADE to PROTECT
    """

    dependencies = [
        ('core', '0002_repairbooking_payment_status'),
    ]

    operations = [
        # Add phone_number
        migrations.AddField(
            model_name='repairbooking',
            name='phone_number',
            field=models.CharField(blank=True, default='', max_length=15),
        ),
        # Add updated_at
        migrations.AddField(
            model_name='repairbooking',
            name='updated_at',
            field=models.DateTimeField(auto_now=True),
        ),
        # Expand payment_status choices (no DB change needed — choices are validated in Python)
        migrations.AlterField(
            model_name='repairbooking',
            name='payment_status',
            field=models.CharField(
                choices=[
                    ('Pending', 'Pending'),
                    ('Paid', 'Paid'),
                    ('Refunded', 'Refunded'),
                    ('Waived', 'Waived'),
                ],
                default='Pending',
                max_length=20,
            ),
        ),
        # Change package FK from CASCADE to PROTECT
        migrations.AlterField(
            model_name='repairbooking',
            name='package',
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.PROTECT,
                to='core.repairpackage',
            ),
        ),
    ]
