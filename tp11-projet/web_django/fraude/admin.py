from django.contrib import admin
from .models import Verification

@admin.register(Verification)
class VerificationAdmin(admin.ModelAdmin):
    list_display = ["date", "montant", "anciennete", "freq_24h", "nuit", "probabilite", "fraude", "version_modele", "id_requete"]
    list_filter = ["fraude", "version_modele"]
    search_fields = ["id_requete"]
