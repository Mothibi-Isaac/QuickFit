from django.db import models
from django.contrib.auth.models import User
import numpy as np
from io import BytesIO
from django.core.files.base import ContentFile
import cv2
from tensorflow.keras.applications import MobileNetV2 
from tensorflow.keras.applications.mobilenet_v2 import preprocess_input, decode_predictions
from tensorflow.keras.preprocessing import image as keras_image
from PIL import Image
import logging
import uuid

# Get the User model

# Shared MobileNetV2 instance (lazy-loaded once)
_mobilenet_model = None


def get_mobilenet_model():
    global _mobilenet_model
    if _mobilenet_model is None:
        _mobilenet_model = MobileNetV2(weights='imagenet', include_top=True)
    return _mobilenet_model


from django.db import models
from django.contrib.auth.models import User

class ClothingItemManager(models.Manager):
    """
    Custom manager for ClothingItem with flexible user filtering
    """
    def for_user(self, user=None):
        """Filter items for specific user or return all items if no user"""
        if user and user.is_authenticated:
            return self.filter(user=user)
        return self.all()  # Return all items when no user or anonymous

class ClothingItem(models.Model):
    CLOTHING_TYPES = [
        ('T-shirt', 'T-shirt'),
        ('Shirt', 'Shirt'),
        ('Pants', 'Pants'),
        ('Jeans', 'Jeans'),
        ('Jacket', 'Jacket'),
        ('Sweater', 'Sweater'),
        ('Dress', 'Dress'),
        ('Skirt', 'Skirt'),
        ('Shorts', 'Shorts'),
        ('Coat', 'Coat'),
        ('Other', 'Other'),
    ]
    
    COLORS = [
        ('red', 'Red'),
        ('blue', 'Blue'),
        ('green', 'Green'),
        ('yellow', 'Yellow'),
        ('black', 'Black'),
        ('white', 'White'),
        ('gray', 'Gray'),
        ('pink', 'Pink'),
        ('purple', 'Purple'),
        ('brown', 'Brown'),
    ]
    
    FORMALITY = [
        ('Casual', 'Casual'),
        ('Smart Casual', 'Smart Casual'),
        ('Business Casual', 'Business Casual'),
        ('Formal', 'Formal'),
    ]
    
    SEASONS = [
        ('All Season', 'All Season'),
        ('Summer', 'Summer'),
        ('Winter', 'Winter'),
        ('Spring', 'Spring'),
        ('Fall', 'Fall'),
    ]
    
    image = models.ImageField(upload_to='clothing_images/')
    clothing_type = models.CharField(max_length=50, choices=CLOTHING_TYPES)
    color = models.CharField(max_length=50, choices=COLORS)
    formality = models.CharField(max_length=50, choices=FORMALITY)
    season = models.CharField(max_length=50, choices=SEASONS)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    def __str__(self):
        return f"{self.get_clothing_type_display()} ({self.get_color_display()})"


    class Meta:
        ordering = ['-created_at']  # Newest items first
        verbose_name = 'Clothing Item'
        verbose_name_plural = 'Clothing Items'
    def classify_clothing_type(self):
        try:
            model = get_mobilenet_model()
            img_path = self.image.path

            img = keras_image.load_img(img_path, target_size=(224, 224))
            x = keras_image.img_to_array(img)
            x = np.expand_dims(x, axis=0)
            x = preprocess_input(x)

            preds = model.predict(x)
            decoded = decode_predictions(preds, top=3)[0]

            label_map = {
                'jean': 'bottom', 'jeans': 'bottom', 'trouser': 'bottom',
                'suit': 'outerwear', 'jacket': 'outerwear', 'parka': 'outerwear', 'coat': 'outerwear',
                'shirt': 'top', 'sweater': 'top', 'tshirt': 'top', 'jersey': 'top',
                'dress': 'dress', 'gown': 'dress',
                'shoe': 'shoes', 'sandal': 'shoes', 'sneaker': 'shoes', 'boot': 'shoes',
                'hat': 'accessory', 'cap': 'accessory', 'scarf': 'accessory', 'glove': 'accessory',
                'shorts': 'bottom',
            }

            for _, label, _ in decoded:
                for key, ctype in label_map.items():
                    if key in label.lower():
                        return ctype
            return 'unknown'
        except Exception as e:
            logging.error(f"Clothing classification error: {e}")
            return 'unknown'

    def extract_features(self):
        try:
            model = MobileNetV2(weights='imagenet', include_top=False, pooling='avg')

            self.image.seek(0)
            img_bytes = self.image.read()
            img = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_COLOR)
            img = cv2.resize(img, (224, 224))
            img = preprocess_input(img)

            features = model.predict(np.expand_dims(img, axis=0))[0]

            out = BytesIO()
            np.save(out, features)
            self.image_features.save(
                f'{self.id}_features.npy',
                ContentFile(out.getvalue()),
                save=False
            )
            self.image.seek(0)
            return True
        except Exception as e:
            logging.error(f"Feature extraction failed: {e}")
            return False

    def save(self, *args, **kwargs):
        is_new = not self.pk
        super().save(*args, **kwargs)

        if self.image:
            current = ClothingItem.objects.get(pk=self.pk)
            if is_new or self.image != current.image:
                self.clothing_type = self.classify_clothing_type()
                self.extract_features()
                super().save(update_fields=["clothing_type", "image_features"])

    def get_feature_vector(self):
        if self.image_features:
            return np.load(BytesIO(self.image_features))
        return None

    class Meta:
        ordering = ['-created_at']


class Outfit(models.Model):
    OCCASION_CHOICES = [
        ('casual', 'Casual'),
        ('work', 'Work'),
        ('date', 'Date Night'),
        ('formal', 'Formal Event'),
        ('sports', 'Sports'),
    ]

    clothing_items = models.ManyToManyField(ClothingItem)
    generated_for = models.ForeignKey('auth.User', on_delete=models.CASCADE)
    occasion = models.CharField(max_length=20, choices=OCCASION_CHOICES)
    weather_condition = models.CharField(max_length=100)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Outfit for {self.occasion} ({self.generated_for.username})"

    def get_items_by_type(self):
        items_by_type = {}
        for item in self.clothing_items.all():
            items_by_type.setdefault(item.clothing_type, []).append(item)
        return items_by_type

    def get_formality_level(self):
        items = self.clothing_items.all()
        return round(sum(i.formality for i in items) / len(items), 2) if items else 0

    class Meta:
        ordering = ['-created_at']

