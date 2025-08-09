from django import forms
from .models import ClothingItem, Outfit

class BaseFormStyle:
    """
    Base styling for all form widgets to maintain consistency
    """
    @staticmethod
    def get_select_attrs(extra_classes=''):
        return {
            'class': f'w-full px-4 py-3 bg-white/10 border border-white/20 rounded-lg text-white focus:outline-none focus:border-white/50 {extra_classes}',
        }

    @staticmethod
    def get_file_input_attrs():
        return {
            'class': 'hidden',
            'accept': 'image/*'
        }

    @staticmethod
    def get_textarea_attrs():
        return {
            'class': 'w-full px-4 py-3 bg-white/10 border border-white/20 rounded-lg text-white focus:outline-none focus:border-white/50',
            'rows': 3
        }

class ClothingItemForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Set empty label for required fields
        for field_name in self.fields:
            if self.fields[field_name].required:
                self.fields[field_name].empty_label = 'Select...'

    class Meta:
        model = ClothingItem
        fields = ['image', 'clothing_type', 'color', 'formality', 'season']
        widgets = {
            'clothing_type': forms.Select(attrs=BaseFormStyle.get_select_attrs()),
            'color': forms.Select(attrs=BaseFormStyle.get_select_attrs()),
            'formality': forms.Select(attrs=BaseFormStyle.get_select_attrs()),
            'season': forms.Select(attrs=BaseFormStyle.get_select_attrs()),
            'image': forms.FileInput(attrs=BaseFormStyle.get_file_input_attrs()),
        }

class ClothingUploadForm(forms.Form):
    image = forms.ImageField(
        label='Upload Clothing Image',
        widget=forms.FileInput(attrs={
            **BaseFormStyle.get_file_input_attrs(),
            'id': 'clothing-image-upload'
        })
    )

class OutfitGenerationForm(forms.Form):
    formality = forms.ChoiceField(
        choices=ClothingItem.FORMALITY,
        widget=forms.Select(attrs={
            **BaseFormStyle.get_select_attrs(),
            'id': 'outfit-formality'
        })
    )
    
    season = forms.ChoiceField(
        choices=ClothingItem.SEASONS,
        widget=forms.Select(attrs={
            **BaseFormStyle.get_select_attrs(),
            'id': 'outfit-season'
        })
    )
    
    occasion = forms.ChoiceField(
        choices=Outfit.OCCASION_CHOICES,
        widget=forms.Select(attrs={
            **BaseFormStyle.get_select_attrs(),
            'id': 'outfit-occasion'
        })
    )

class OutfitForm(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        
        if user:
            self.fields['clothing_items'].queryset = ClothingItem.objects.filter(user=user)

    class Meta:
        model = Outfit
        fields = ['clothing_items', 'occasion', 'weather_condition', 'notes']
        widgets = {
            'clothing_items': forms.SelectMultiple(
                attrs={
                    **BaseFormStyle.get_select_attrs('h-auto'),
                    'id': 'outfit-items'
                }
            ),
            'occasion': forms.Select(
                attrs={
                    **BaseFormStyle.get_select_attrs(),
                    'id': 'outfit-occasion'
                }
            ),
            'weather_condition': forms.TextInput(
                attrs={
                    **BaseFormStyle.get_select_attrs(),
                    'id': 'outfit-weather'
                }
            ),
            'notes': forms.Textarea(
                attrs={
                    **BaseFormStyle.get_textarea_attrs(),
                    'id': 'outfit-notes'
                }
            ),
        }

# Alias for backward compatibility
QuickFitForm = ClothingItemForm