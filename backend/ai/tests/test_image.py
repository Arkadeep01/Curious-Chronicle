import io
from unittest.mock import patch

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.utils import timezone
from PIL import Image
from rest_framework.test import APITestCase

from ai.constants import GenerationStatus, GenerationType
from ai.models import AIGeneratedImage, AIGeneration, AIImageJob, AIQuotaCounter, AIUsageLog
from ai.providers.base import GeneratedImageData, ImageGenerationResult
from ai.tests.test_permissions import make_user


def make_png_bytes(color=(255, 0, 0)):
    buf = io.BytesIO()
    Image.new('RGB', (64, 64), color=color).save(buf, format='PNG')
    return buf.getvalue()


SETTINGS = {
    'AI_ENABLED': True,
    'AI_TEXT_PROVIDER': 'mock',
    'AI_TEXT_MODEL': 'mock-text',
    'AI_IMAGE_PROVIDER': 'mock',
    'AI_IMAGE_MODEL': 'mock-image',
    'AI_DAILY_TEXT_LIMIT': 20,
    'AI_DAILY_IMAGE_LIMIT': 5,
    'AI_IMAGE_ASYNC': False,
    'AI_THROTTLE_RATE': '1000/min',
    'AI_TEXT_THROTTLE_RATE': '1000/min',
    'AI_IMAGE_THROTTLE_RATE': '1000/min',
}


@override_settings(**SETTINGS)
class ImageGenerationTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user = make_user('img@example.com', 'imguser')
        self.client.force_authenticate(self.user)

    def post_generate(self, payload):
        return self.client.post('/api/ai/generate/image/', payload, format='json')

    def test_auth_required(self):
        self.client.force_authenticate(user=None)
        res = self.post_generate({'prompt': 'A mountain'})
        self.assertEqual(res.status_code, 401)

    def test_generate_image_success(self):
        res = self.post_generate({'prompt': 'A serene mountain landscape', 'style': 'editorial', 'aspect_ratio': '16:9', 'image_count': 1})
        self.assertIn(res.status_code, (200, 202))
        job_id = res.data['job_id']
        status_res = self.client.get(f'/api/ai/jobs/{job_id}/')
        self.assertEqual(status_res.status_code, 200)
        self.assertEqual(status_res.data['status'], GenerationStatus.SUCCEEDED)
        res = status_res
        self.assertEqual(len(res.data['images']), 1)
        img = res.data['images'][0]
        self.assertTrue(img['url'])
        self.assertEqual(img['mime_type'], 'image/png')
        job = AIImageJob.objects.get(request_id=res.data['job_id'])
        self.assertEqual(job.user, self.user)
        self.assertTrue(AIGeneratedImage.objects.filter(job=job).exists())
        usage = AIUsageLog.objects.get(generation__request_id=job.generation.request_id)
        self.assertEqual(usage.image_count, 1)
        counter = AIQuotaCounter.objects.get(user=self.user, generation_type=GenerationType.IMAGE, usage_date=timezone.localdate())
        self.assertEqual(counter.used_count, 1)

    def test_invalid_style_rejected(self):
        res = self.post_generate({'prompt': 'A mountain', 'style': 'neon-chaos'})
        self.assertEqual(res.status_code, 400)

    def test_invalid_aspect_ratio_rejected(self):
        res = self.post_generate({'prompt': 'A mountain', 'aspect_ratio': '21:9'})
        self.assertEqual(res.status_code, 400)

    def test_quota_exceeded(self):
        with override_settings(AI_DAILY_IMAGE_LIMIT=1):
            first = self.post_generate({'prompt': 'one'})
            second = self.post_generate({'prompt': 'two'})
        self.assertIn(first.status_code, (200, 202))
        self.assertEqual(second.status_code, 429)

    def test_job_status_endpoint_scoped_to_user(self):
        res = self.post_generate({'prompt': 'A lake'})
        job_id = res.data['job_id']
        other = make_user('other@example.com', 'other')
        self.client.force_authenticate(other)
        res2 = self.client.get(f'/api/ai/jobs/{job_id}/')
        self.assertEqual(res2.status_code, 403)

    def test_accept_image_and_delete_unaccepted(self):
        res = self.post_generate({'prompt': 'A forest'})
        image_id = res.data['images'][0]['id']
        accept = self.client.post(f'/api/ai/images/{image_id}/accept/')
        self.assertEqual(accept.status_code, 200)
        self.assertTrue(AIGeneratedImage.objects.get(id=image_id).is_accepted)
        # accepted image should not be deletable through delete endpoint? it is accepted but not referenced by post
        delete = self.client.delete(f'/api/ai/images/{image_id}/')
        self.assertEqual(delete.status_code, 204)

    def test_cannot_delete_image_referenced_by_post(self):
        # create post with accepted ai image
        from api.models import Category, Post
        cat = Category.objects.create(title='Tech')
        res = self.post_generate({'prompt': 'A desk'})
        image_id = res.data['images'][0]['id']
        post = Post.objects.create(user=self.user, title='T', description='d', category=cat, status='Active')
        # attach image file path to post
        img = AIGeneratedImage.objects.get(id=image_id)
        img.is_accepted = True
        img.save(update_fields=['is_accepted'])
        post.image = img.image.name
        post.save(update_fields=['image'])
        delete = self.client.delete(f'/api/ai/images/{image_id}/')
        self.assertEqual(delete.status_code, 400)
        self.assertTrue(AIGeneratedImage.objects.filter(id=image_id).exists())

    def test_provider_failure_marks_job_failed(self):
        class BadProvider:
            name = 'mock'
            model = 'mock-image'
            def generate(self, request):
                raise RuntimeError('boom')
        with patch('ai.services.image_service.get_image_provider', return_value=BadProvider()):
            res = self.post_generate({'prompt': 'A city'})
        # job may be processed sync; should fail
        self.assertIn(res.status_code, (200, 202, 500, 502))
        job = AIImageJob.objects.latest('created_at')
        self.assertEqual(job.status, GenerationStatus.FAILED)
        gen = AIGeneration.objects.get(id=job.generation_id)
        self.assertEqual(gen.status, GenerationStatus.FAILED)

    def test_idempotency_returns_existing_job(self):
        payload = {'prompt': 'A beach', 'idempotency_key': 'same-key'}
        first = self.post_generate(payload)
        second = self.post_generate(payload)
        self.assertEqual(first.data['job_id'], second.data['job_id'])
        self.assertEqual(AIImageJob.objects.count(), 1)

    def test_ai_image_can_be_used_for_post_cover(self):
        from api.models import Category
        cat = Category.objects.create(title='Tech')
        res = self.post_generate({'prompt': 'A blog cover'})
        image_id = res.data['images'][0]['id']
        post_res = self.client.post('/api/v1/author/dashboard/post-create/', {
            'title': 'My Post',
            'description': '<p>Hello</p>',
            'category': cat.id,
            'tags': 'a,b',
            'post_status': 'Active',
            'ai_image_id': image_id,
        }, format='multipart')
        self.assertEqual(post_res.status_code, 201)
        from api.models import Post
        post = Post.objects.get(id=post_res.data['post_id'])
        self.assertTrue(post.image.name)
        self.assertTrue(AIGeneratedImage.objects.get(id=image_id).is_accepted)

    def test_invalid_provider_image_rejected(self):
        bad = ImageGenerationResult(images=(GeneratedImageData(content=b'not-an-image', mime_type='image/png', width=1, height=1),), provider='mock', model='mock-image', image_count=1)
        with patch('ai.services.image_service.get_image_provider') as gp:
            provider = type('P', (), {'name':'mock','model':'mock-image','generate':lambda self, req: bad})()
            gp.return_value = provider
            res = self.post_generate({'prompt': 'bad image'})
        job = AIImageJob.objects.latest('created_at')
        self.assertEqual(job.status, GenerationStatus.FAILED)

    def test_manual_upload_still_works_when_no_ai_image(self):
        from api.models import Category
        cat = Category.objects.create(title='Tech')
        image = SimpleUploadedFile('cover.png', make_png_bytes(), content_type='image/png')
        post_res = self.client.post('/api/v1/author/dashboard/post-create/', {
            'title': 'Manual Post',
            'description': '<p>Hello</p>',
            'category': cat.id,
            'tags': 'a,b',
            'post_status': 'Active',
            'image': image,
        }, format='multipart')
        self.assertEqual(post_res.status_code, 201)
