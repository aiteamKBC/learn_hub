"""Bundles become packages: copy each course bundle into a package with the same courses
and seat price (insert only; the old bundle rows stay for purchase history). The copies
have no personal price yet, so learners don't see them until the admin sets one."""

from django.db import migrations
from django.utils.text import slugify


def copy(apps, schema_editor):
    db = schema_editor.connection.alias
    Bundle = apps.get_model("corporate", "CourseBundle")
    Package = apps.get_model("commerce", "CashPackage")
    PackageCourse = apps.get_model("commerce", "CashPackageCourse")
    for b in Bundle.objects.using(db).all():
        slug = f"{slugify(b.title)[:100] or 'package'}-{b.id.hex[-6:]}"
        if Package.objects.using(db).filter(slug=slug).exists():
            continue  # already copied
        pkg = Package.objects.using(db).create(
            name=b.title[:200],
            slug=slug,
            description=b.description[:4000],
            price_tier=None,
            seat_price_minor=b.seat_price_minor,
            is_active=b.is_active,
        )
        items = apps.get_model("corporate", "BundleCourse").objects.using(db).filter(bundle=b)
        PackageCourse.objects.using(db).bulk_create(
            [PackageCourse(package=pkg, course_id=i.course_id, position=i.position) for i in items]
        )


class Migration(migrations.Migration):
    dependencies = [
        ("corporate", "0028_packages_for_companies"),
        ("commerce", "0014_packages_for_companies"),
    ]
    operations = [migrations.RunPython(copy, migrations.RunPython.noop)]
