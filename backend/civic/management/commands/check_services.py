"""Explicit checks against external services using only synthetic content."""
import hashlib
import io
import uuid
from types import SimpleNamespace

from django.core.management.base import BaseCommand, CommandError
from civic import adapters, media


class Command(BaseCommand):
    def add_arguments(self, parser):
        parser.add_argument("service", choices=["gemini", "cloudinary"])

    def handle(self, *args, **options):
        try:
            if options["service"] == "gemini":
                adapters.summarize("Synthetic test. A public tap is dripping in fictional Cedar Ward. Please repair it.")
                self.stdout.write("Gemini returned a structured summary.")
            else:
                self.cloudinary()
        except CommandError:
            raise
        except Exception as error:
            raise CommandError(f"Service check failed ({type(error).__name__}). Check settings, credentials and network.") from None

    def cloudinary(self):
        adapters.configured("CLOUDINARY_URL")
        from PIL import Image
        import cloudinary.uploader
        buffer = io.BytesIO()
        Image.new("RGB", (12, 12), "green").save(buffer, format="PNG")
        data = buffer.getvalue()
        key = "civic/check-" + uuid.uuid4().hex + ".png"
        result = cloudinary.uploader.upload(data, resource_type="raw", type="authenticated",
                                            public_id=key, overwrite=False, timeout=30)
        probe = SimpleNamespace(key=result["public_id"], cloud=True,
                                digest=hashlib.sha256(data).hexdigest())
        try:
            media.read(probe)
        finally:
            removed = cloudinary.uploader.destroy(probe.key, resource_type="raw",
                                                  type="authenticated", invalidate=True, timeout=30)
            if removed.get("result") != "ok":
                raise CommandError("Verify cleanup of the synthetic image " + probe.key)
        self.stdout.write("Cloudinary authenticated upload, verified read and cleanup passed.")
