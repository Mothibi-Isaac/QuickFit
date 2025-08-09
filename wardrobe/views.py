# wardrobe/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.core.cache import cache
from django.http import JsonResponse
from .models import ClothingItem, Outfit
from .forms import ClothingItemForm, OutfitGenerationForm, ClothingUploadForm
from .ml_model import predict_clothing_type_and_color
import requests
import random
import tempfile
import os

# Weather API configuration
WEATHER_API_KEY = "5958138e72172488638e60d08ce1cbdf"

def get_weather(location="Kimberley,ZA"):
    """Fetch weather data with error handling"""
    try:
        cache_key = f"weather_{location}"
        cached = cache.get(cache_key)
        if cached:
            return cached
            
        url = f"http://api.openweathermap.org/data/2.5/weather?q={location}&appid={WEATHER_API_KEY}&units=metric"
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        weather_info = {
            'temperature': round(data['main']['temp']),
            'condition': data['weather'][0]['main'],
            'description': data['weather'][0]['description'],
            'humidity': data['main']['humidity'],
            'wind_speed': round(data['wind']['speed'] * 3.6, 1),
            'icon': data['weather'][0]['icon'],
            'city': data['name'],
            'feels_like': round(data['main']['feels_like']),
            'full_str': f"{round(data['main']['temp'])}°C, {data['weather'][0]['main']}",
            'error': None
        }
        
        cache.set(cache_key, weather_info, timeout=1800)
        return weather_info
        
    except requests.exceptions.RequestException as e:
        print(f"⚠️ Weather API error: {e}")
        return {
            'temperature': 24,
            'condition': 'Clear',
            'description': 'Sunny with clear skies',
            'humidity': 45,
            'wind_speed': 12.0,
            'icon': '01d',
            'city': location.split(',')[0] if ',' in location else location,
            'feels_like': 26,
            'full_str': "24°C, Sunny",
            'error': "Weather data unavailable, showing default conditions"
        }

def get_sample_items():
    """Get sample clothing items for anonymous users"""
    sample_items = [
        {
            'name': 'White Cotton T-Shirt',
            'clothing_type': 'top',
            'color': 'white',
            'formality': 1,
            'suitable_weather': ['warm', 'hot'],
            'image': None
        },
        {
            'name': 'Blue Jeans',
            'clothing_type': 'bottom',
            'color': 'blue',
            'formality': 1,
            'suitable_weather': ['cool', 'warm'],
            'image': None
        },
        {
            'name': 'Black Dress Shoes',
            'clothing_type': 'shoes',
            'color': 'black',
            'formality': 3,
            'suitable_weather': ['cool', 'warm'],
            'image': None
        },
        {
            'name': 'White Sneakers',
            'clothing_type': 'shoes',
            'color': 'white',
            'formality': 1,
            'suitable_weather': ['cool', 'warm', 'hot'],
            'image': None
        },
        {
            'name': 'Black Blazer',
            'clothing_type': 'outerwear',
            'color': 'black',
            'formality': 3,
            'suitable_weather': ['cool', 'cold'],
            'image': None
        },
        {
            'name': 'Casual Button-Down Shirt',
            'clothing_type': 'top',
            'color': 'blue',
            'formality': 2,
            'suitable_weather': ['cool', 'warm'],
            'image': None
        },
        {
            'name': 'Black Dress Pants',
            'clothing_type': 'bottom',
            'color': 'black',
            'formality': 3,
            'suitable_weather': ['cool', 'warm'],
            'image': None
        },
        {
            'name': 'Light Sweater',
            'clothing_type': 'top',
            'color': 'gray',
            'formality': 2,
            'suitable_weather': ['cool', 'cold'],
            'image': None
        },
        {
            'name': 'Summer Dress',
            'clothing_type': 'dress',
            'color': 'yellow',
            'formality': 2,
            'suitable_weather': ['warm', 'hot'],
            'image': None
        },
        {
            'name': 'Denim Jacket',
            'clothing_type': 'outerwear',
            'color': 'blue',
            'formality': 1,
            'suitable_weather': ['cool'],
            'image': None
        }
    ]
    
    class SampleItem:
        def __init__(self, data):
            self.name = data['name']
            self.clothing_type = data['clothing_type']
            self.color = data['color']
            self.formality = data['formality']
            self.suitable_weather = data['suitable_weather']
            self.image = data['image']
            self.id = f"sample_{data['name'].lower().replace(' ', '_')}"
            
        def get_clothing_type_display(self):
            type_mapping = {
                'top': 'Top',
                'bottom': 'Bottom',
                'shoes': 'Shoes',
                'outerwear': 'Outerwear',
                'dress': 'Dress',
                'accessory': 'Accessory'
            }
            return type_mapping.get(self.clothing_type, self.clothing_type.title())
            
        def get_color_display(self):
            return self.color.title()
            
        def get_formality_display(self):
            formality_mapping = {
                1: 'Casual',
                2: 'Business',
                3: 'Formal'
            }
            return formality_mapping.get(self.formality, 'Unknown')
    
    return [SampleItem(item) for item in sample_items]

def get_user_items(user):
    """Get items for authenticated users or sample items for anonymous users"""
    if user.is_authenticated:
        user_items = ClothingItem.objects.filter(user=user)
        return user_items if user_items.exists() else get_sample_items()
    return get_sample_items()

def get_weather_category(temperature):
    """Categorize weather based on temperature"""
    if temperature <= 10:
        return 'cold'
    elif temperature <= 20:
        return 'cool'
    elif temperature <= 28:
        return 'warm'
    else:
        return 'hot'

def get_formality_level(occasion):
    """Get formality level based on occasion"""
    formal_occasions = ['business', 'formal', 'work', 'interview', 'wedding', 'date_night']
    business_occasions = ['business_casual', 'office', 'meeting']
    
    if occasion in formal_occasions:
        return 3
    elif occasion in business_occasions:
        return 2
    else:
        return 1

def generate_outfit_logic(items, weather_info, occasion):
    """Generate outfit from available items"""
    temperature = weather_info['temperature']
    weather_category = get_weather_category(temperature)
    required_formality = get_formality_level(occasion)
    
    suitable_items = []
    for item in items:
        if hasattr(item, 'suitable_weather'):
            if weather_category in item.suitable_weather and item.formality <= required_formality:
                suitable_items.append(item)
        else:
            suitable_items.append(item)
    
    if not suitable_items:
        suitable_items = items
    
    selected_items = []
    categories = ['top', 'bottom', 'shoes']
    if temperature <= 15:
        categories.append('outerwear')
    
    for category in categories:
        category_items = [item for item in suitable_items if item.clothing_type == category]
        if category_items:
            selected_items.append(random.choice(category_items))
    
    if len(selected_items) < 3:
        remaining_items = [item for item in suitable_items if item not in selected_items]
        while len(selected_items) < 3 and remaining_items:
            selected_items.append(remaining_items.pop(0))
    
    return selected_items[:5]

def generate_avatar_layers(selected_items):
    """Generate avatar layers from selected items"""
    layers = []
    for item in selected_items:
        layer = {
            'type': item.clothing_type,
            'name': item.name,
            'image': item.image.url if item.image else f'/static/images/default-{item.clothing_type}.png'
        }
        layers.append(layer)
    return layers

# MAIN VIEWS - ALL ACCESSIBLE TO ANY USER

def home(request):
    """Home page accessible to all users"""
    weather_info = get_weather()
    recent_outfits = None
    
    if request.user.is_authenticated:
        recent_outfits = Outfit.objects.filter(user=request.user).order_by('-created_at')[:3]
    
    return render(request, 'wardrobe/home.html', {
        'weather_info': weather_info,
        'recent_outfits': recent_outfits
    })

def wardrobe_view(request):
    """Main wardrobe view - accessible to all users"""
    try:
        items = get_user_items(request.user)
        weather_info = get_weather()
        
        if request.method == 'POST':
            if 'image' in request.FILES:
                return handle_image_upload(request, items, weather_info)
            else:
                form = ClothingItemForm(request.POST, request.FILES)
                if form.is_valid():
                    item = form.save(commit=False)
                    # Only assign user if authenticated
                    if request.user.is_authenticated:
                        item.user = request.user
                        item.save()
                        messages.success(request, f'"{item.name}" has been added to your wardrobe!')
                    else:
                        messages.info(request, "Item preview saved! Sign up to save items permanently.")
                    return redirect('wardrobe_view')
        else:
            form = ClothingItemForm()
            upload_form = ClothingUploadForm()
            
        return render(request, 'wardrobe/quickfit_form.html', {
            'items': items,
            'form': form,
            'upload_form': upload_form if 'upload_form' in locals() else None,
            'weather_info': weather_info,
            'is_authenticated': request.user.is_authenticated
        })
        
    except Exception as e:
        return render(request, 'wardrobe/quickfit_form.html', {
            'error': str(e),
            'items': [],
            'form': ClothingItemForm(),
            'weather_info': get_weather(),
            'is_authenticated': request.user.is_authenticated
        })

def handle_image_upload(request, items, weather_info):
    """Handle clothing item image upload for ML detection"""
    upload_form = ClothingUploadForm(request.POST, request.FILES)
    if upload_form.is_valid():
        image_file = request.FILES['image']
        
        with tempfile.NamedTemporaryFile(delete=False) as temp_file:
            for chunk in image_file.chunks():
                temp_file.write(chunk)
            temp_file_path = temp_file.name
        
        try:
            clothing_type, color = predict_clothing_type_and_color(temp_file_path)
            form = ClothingItemForm(initial={
                'clothing_type': clothing_type,
                'color': color
            })
            request.session['temp_image_path'] = temp_file_path
            
            message = "Item detected! Review the details below."
            if not request.user.is_authenticated:
                message += " Sign up to save items permanently."
            messages.success(request, message)
            
            return render(request, 'wardrobe/quickfit_form.html', {
                'form': form,
                'items': items,
                'weather_info': weather_info,
                'detected_type': clothing_type,
                'detected_color': color,
                'upload_form': ClothingUploadForm(),
                'is_authenticated': request.user.is_authenticated
            })
        except Exception as e:
            messages.error(request, f"Could not process image: {str(e)}")
        finally:
            if os.path.exists(temp_file_path):
                os.unlink(temp_file_path)
    
    return redirect('wardrobe_view')

def add_item(request):
    """Add new clothing item - accessible to all users"""
    if request.method == 'POST':
        form = ClothingItemForm(request.POST, request.FILES)
        if form.is_valid():
            item = form.save(commit=False)
            if request.user.is_authenticated:
                item.user = request.user
                item.save()
                messages.success(request, f'"{item.name}" has been added to your wardrobe!')
            else:
                messages.info(request, "Item preview created! Sign up to save items permanently.")
            return redirect('wardrobe_view')
    else:
        form = ClothingItemForm()
    
    return render(request, 'wardrobe/quickfit_form.html', {
        'form': form,
        'weather_info': get_weather(),
        'is_authenticated': request.user.is_authenticated
    })

def edit_item(request, item_id):
    """Edit item - only for authenticated users with their own items"""
    if not request.user.is_authenticated:
        messages.warning(request, "Please log in to edit items.")
        return redirect('wardrobe_view')
    
    item = get_object_or_404(ClothingItem, id=item_id, user=request.user)
    
    if request.method == 'POST':
        form = ClothingItemForm(request.POST, request.FILES, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, f'"{item.name}" has been updated!')
            return redirect('wardrobe_view')
    else:
        form = ClothingItemForm(instance=item)
    
    return render(request, 'wardrobe/edit_item.html', {
        'form': form,
        'item': item,
        'weather_info': get_weather()
    })

def delete_item(request, item_id):
    """Delete item - only for authenticated users with their own items"""
    if not request.user.is_authenticated:
        messages.warning(request, "Please log in to delete items.")
        return redirect('wardrobe_view')
    
    item = get_object_or_404(ClothingItem, id=item_id, user=request.user)
    
    if request.method == 'POST':
        item_name = item.name
        item.delete()
        messages.success(request, f'"{item_name}" has been removed from your wardrobe.')
        return redirect('wardrobe_view')
    
    return render(request, 'wardrobe/delete_item.html', {'item': item})

def generate_outfit_view(request):
    """Generate outfit - accessible to all users"""
    weather_info = None
    
    if request.method == 'POST':
        form = OutfitGenerationForm(request.POST)
        if form.is_valid():
            occasion = form.cleaned_data['occasion']
            location = form.cleaned_data.get('location', 'Kimberley,ZA')
            
            weather_info = get_weather(location)
            items = get_user_items(request.user)
            
            if not items:
                messages.error(request, "No clothing items available for outfit generation.")
                return redirect('generate_outfit')
            
            selected_items = generate_outfit_logic(items, weather_info, occasion)
            
            if not selected_items:
                messages.error(request, "Sorry, we couldn't generate an outfit. Please try again.")
                return redirect('generate_outfit')
            
            # Create outfit record only for authenticated users
            outfit = None
            if request.user.is_authenticated:
                outfit = Outfit.objects.create(
                    user=request.user,
                    occasion=occasion,
                    weather_condition=weather_info['condition'],
                    temperature=weather_info['temperature']
                )
                # Add items to outfit (only real database objects)
                for item in selected_items:
                    if hasattr(item, 'id') and isinstance(item.id, int):
                        outfit.items.add(item)
            
            avatar_layers = generate_avatar_layers(selected_items)
            
            # Store outfit data in session
            request.session['outfit_data'] = {
                'occasion': occasion,
                'weather_info': weather_info,
                'selected_items': [
                    {
                        'name': item.name,
                        'clothing_type': item.clothing_type,
                        'color': item.color,
                        'formality': item.formality,
                        'image_url': item.image.url if item.image else None
                    } for item in selected_items
                ],
                'avatar_layers': avatar_layers
            }
            
            success_message = f"Perfect! We've generated an outfit for your {occasion} occasion."
            if not request.user.is_authenticated:
                success_message += " Sign up to save your outfits!"
            messages.success(request, success_message)
            
            return redirect('outfit_result')
        else:
            messages.error(request, "Please correct the errors below.")
    else:
        form = OutfitGenerationForm()
        weather_info = get_weather()
    
    return render(request, 'wardrobe/generate_outfit.html', {
        'form': form,
        'weather_info': weather_info,
        'is_authenticated': request.user.is_authenticated
    })

def outfit_result(request):
    """Display generated outfit results - accessible to all users"""
    outfit_data = request.session.get('outfit_data')
    
    if not outfit_data:
        messages.error(request, "No outfit data found. Please generate an outfit first.")
        return redirect('generate_outfit')
    
    class SessionItem:
        def __init__(self, data):
            self.name = data['name']
            self.clothing_type = data['clothing_type']
            self.color = data['color']
            self.formality = data['formality']
            self.image = type('obj', (object,), {'url': data['image_url']}) if data['image_url'] else None
            
        def get_clothing_type_display(self):
            return self.clothing_type.replace('_', ' ').title()
            
        def get_color_display(self):
            return self.color.title()
            
        def get_formality_display(self):
            formality_mapping = {1: 'Casual', 2: 'Business', 3: 'Formal'}
            return formality_mapping.get(self.formality, 'Unknown')
    
    selected_items = [SessionItem(item_data) for item_data in outfit_data['selected_items']]
    
    context = {
        'outfit': {'occasion': outfit_data['occasion']},
        'weather_info': outfit_data['weather_info'],
        'selected_items': selected_items,
        'avatar_layers': outfit_data['avatar_layers'],
        'occasion': outfit_data['occasion'],
        'is_authenticated': request.user.is_authenticated
    }
    
    return render(request, 'wardrobe/outfit_result.html', context)

def outfit_preview(request):
    """Preview outfit - accessible to all users"""
    outfit_data = request.session.get('outfit_data')
    
    if not outfit_data:
        messages.error(request, "No outfit data found. Please generate an outfit first.")
        return redirect('generate_outfit')
    
    class SessionItem:
        def __init__(self, data):
            self.name = data['name']
            self.clothing_type = data['clothing_type']
            self.color = data['color']
            self.formality = data['formality']
            self.image = type('obj', (object,), {'url': data['image_url']}) if data['image_url'] else None
            
        def get_clothing_type_display(self):
            return self.clothing_type.replace('_', ' ').title()
            
        def get_color_display(self):
            return self.color.title()
            
        def get_formality_display(self):
            formality_mapping = {1: 'Casual', 2: 'Business', 3: 'Formal'}
            return formality_mapping.get(self.formality, 'Unknown')
    
    outfit_items = [SessionItem(item_data) for item_data in outfit_data['selected_items']]
    
    context = {
        'occasion': outfit_data['occasion'],
        'weather_info': outfit_data['weather_info'],
        'outfit_items': outfit_items,
        'avatar_layers': outfit_data['avatar_layers'],
        'is_authenticated': request.user.is_authenticated
    }
    
    return render(request, 'wardrobe/outfit_preview.html', context)

def social_feed(request):
    """Social feed view - accessible to all users"""
    public_outfits = Outfit.objects.filter(
        user__isnull=False
    ).select_related('user').prefetch_related('items').order_by('-created_at')[:20]
    
    return render(request, 'wardrobe/social_feed.html', {
        'outfits': public_outfits,
        'is_authenticated': request.user.is_authenticated
    })

def outfit_history(request):
    """Display user's outfit history - authenticated users only"""
    if not request.user.is_authenticated:
        messages.warning(request, "Please log in to view your outfit history.")
        return redirect('wardrobe_view')
    
    outfits = Outfit.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'wardrobe/outfit_history.html', {'outfits': outfits})

# Alternative wardrobe view (keeping for backward compatibility)
def wardrobe(request):
    """Alternative wardrobe view - redirects to main wardrobe_view"""
    return redirect('wardrobe_view')

# API endpoint for AJAX weather updates
def get_weather_api(request):
    """API endpoint to get weather data - accessible to all users"""
    location = request.GET.get('location', 'Kimberley,ZA')
    weather_info = get_weather(location)
    return JsonResponse(weather_info)

def add_clothing(request):
    if request.method == 'POST':
        form = ClothingItemForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('wardrobe_view')  # Redirect to your main wardrobe view
    else:
        form = ClothingItemForm()
    return render(request, 'wardrobe/quickfit_form.html', {'form': form})