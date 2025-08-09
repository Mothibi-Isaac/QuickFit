# wardrobe/ml_model.py
import torch
import torchvision.transforms as transforms
from torchvision import models
from PIL import Image
import os
import numpy as np
from colorthief import ColorThief
from io import BytesIO

# Load pre-trained ResNet50 model
model = models.resnet50(pretrained=True)
model.eval()
# Add this at the end of ml_model.py


# Load clothing-only ImageNet classes
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BASE_DIR, 'imagenet_clothing_classes.txt')) as f:
    idx_to_label = [line.strip() for line in f.readlines()]

# Image pre-processing
preprocess = transforms.Compose([
    transforms.Resize(256),
    transforms.CenterCrop(224),
    transforms.ToTensor(),
    transforms.Normalize(
        mean=[0.485, 0.456, 0.406],
        std=[0.229, 0.224, 0.225]
    )
])

# Color mapping
COLOR_NAMES = {
    'red': ['#FF0000', '#FF4500', '#DC143C'],
    'blue': ['#0000FF', '#1E90FF', '#4169E1'],
    'green': ['#008000', '#2E8B57', '#3CB371'],
    'yellow': ['#FFFF00', '#FFD700', '#FFA500'],
    'black': ['#000000', '#1A1A1A', '#333333'],
    'white': ['#FFFFFF', '#F5F5F5', '#F8F8FF'],
    'gray': ['#808080', '#A9A9A9', '#C0C0C0'],
    'pink': ['#FFC0CB', '#FF69B4', '#DB7093'],
    'purple': ['#800080', '#9370DB', '#9932CC'],
    'brown': ['#A52A2A', '#8B4513', '#D2691E']
}

def get_dominant_color(image_path):
    color_thief = ColorThief(image_path)
    dominant_color = color_thief.get_color(quality=1)
    return dominant_color

def rgb_to_hex(rgb):
    return '#%02x%02x%02x' % rgb

def detect_color_name(rgb_color):
    hex_color = rgb_to_hex(rgb_color)
    min_distance = float('inf')
    closest_color = 'unknown'
    
    for color_name, hex_values in COLOR_NAMES.items():
        for hex_value in hex_values:
            distance = color_distance(hex_color, hex_value)
            if distance < min_distance:
                min_distance = distance
                closest_color = color_name
    
    return closest_color

def color_distance(hex1, hex2):
    rgb1 = hex_to_rgb(hex1)
    rgb2 = hex_to_rgb(hex2)
    return sum((a - b) ** 2 for a, b in zip(rgb1, rgb2)) ** 0.5

def hex_to_rgb(hex_color):
    hex_color = hex_color.lstrip('#')
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))

def predict_clothing_type_and_color(image_path):
    # Predict clothing type
    image = Image.open(image_path).convert('RGB')
    input_tensor = preprocess(image)
    input_batch = input_tensor.unsqueeze(0)
    
    with torch.no_grad():
        output = model(input_batch)
    
    probs = torch.nn.functional.softmax(output[0], dim=0)
    top_prob, top_idx = torch.topk(probs, 1)
    clothing_type = idx_to_label[top_idx.item()]
    
    # Predict color
    dominant_color = get_dominant_color(image_path)
    color_name = detect_color_name(dominant_color)
    
    return clothing_type, color_name

def predict_clothing_type(image_path):
    """Predict only the clothing type (without color)."""
    clothing_type, _ = predict_clothing_type_and_color(image_path)
    return clothing_type