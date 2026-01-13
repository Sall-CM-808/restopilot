from django.contrib import admin

from django.contrib.auth.admin import UserAdmin

from .models import Caisse, Commande, Depense, Paiement, Panier, PanierItem, Plat, TableRestaurant, User

# Register your models here.


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "role", "is_active", "is_staff", "is_superuser")
    list_filter = ("role", "is_active", "is_staff", "is_superuser")


@admin.register(TableRestaurant)
class TableRestaurantAdmin(admin.ModelAdmin):
    list_display = ("numero_table", "nombre_places", "utilisateur")
    search_fields = ("numero_table", "utilisateur__username")


@admin.register(Plat)
class PlatAdmin(admin.ModelAdmin):
    list_display = ("nom", "prix_unitaire", "disponible")
    list_filter = ("disponible",)
    search_fields = ("nom",)


@admin.register(Panier)
class PanierAdmin(admin.ModelAdmin):
    list_display = ("id", "table", "actif", "date_creation")
    list_filter = ("actif",)
    search_fields = ("table__numero_table",)


@admin.register(PanierItem)
class PanierItemAdmin(admin.ModelAdmin):
    list_display = ("id", "panier", "plat", "quantite", "prix_unitaire")
    search_fields = ("panier__table__numero_table", "plat__nom")


@admin.register(Commande)
class CommandeAdmin(admin.ModelAdmin):
    list_display = ("id", "table", "statut", "montant_total", "date_commande")
    list_filter = ("statut",)
    search_fields = ("table__numero_table",)


@admin.register(Paiement)
class PaiementAdmin(admin.ModelAdmin):
    list_display = ("id", "commande", "montant", "date_paiement", "valide_par")
    search_fields = ("commande__table__numero_table", "valide_par__username")


@admin.register(Caisse)
class CaisseAdmin(admin.ModelAdmin):
    list_display = ("id", "solde_actuel")


@admin.register(Depense)
class DepenseAdmin(admin.ModelAdmin):
    list_display = ("id", "motif", "montant", "date", "cree_par", "cree_le")
    search_fields = ("motif", "cree_par__username")
    list_filter = ("date",)
