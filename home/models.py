from django.db import models
from django.contrib.auth.models import AbstractUser

# Create your models here.


class User(AbstractUser):
    class Role(models.TextChoices):
        RTABLE = "RTABLE", "Rtable"
        RSERVENT = "RSERVENT", "Rservent"
        RCUISINIER = "RCUISINIER", "Rcuisinier"
        RCOMPTABLE = "RCOMPTABLE", "Rcomptable"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.RSERVENT)
    avatar = models.ImageField(upload_to="avatars/", blank=True, null=True)


class TableRestaurant(models.Model):
    numero_table = models.CharField(max_length=20, unique=True)
    nombre_places = models.PositiveSmallIntegerField(default=1)
    utilisateur = models.OneToOneField(User, on_delete=models.PROTECT, related_name="table_restaurant")

    def __str__(self) -> str:
        return self.numero_table


class Plat(models.Model):
    nom = models.CharField(max_length=255)
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=2)
    image = models.ImageField(upload_to="plats/", blank=True, null=True)
    disponible = models.BooleanField(default=True)

    def __str__(self) -> str:
        return self.nom


class Panier(models.Model):
    table = models.ForeignKey(TableRestaurant, on_delete=models.PROTECT, related_name="paniers")
    date_creation = models.DateTimeField(auto_now_add=True)
    actif = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["table"], condition=models.Q(actif=True), name="unique_active_cart_per_table"),
        ]

    def __str__(self) -> str:
        return f"Panier {self.id} - {self.table.numero_table}"


class PanierItem(models.Model):
    panier = models.ForeignKey(Panier, on_delete=models.CASCADE, related_name="items")
    plat = models.ForeignKey(Plat, on_delete=models.PROTECT, related_name="panier_items")
    quantite = models.PositiveSmallIntegerField(default=1)
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        unique_together = ("panier", "plat")


class Commande(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "EN_ATTENTE", "En attente"
        SERVIE = "SERVIE", "Servie"
        PAYEE = "PAYEE", "Payée"

    table = models.ForeignKey(TableRestaurant, on_delete=models.PROTECT, related_name="commandes")
    montant_total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    statut = models.CharField(max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE)
    date_commande = models.DateTimeField(auto_now_add=True)

    def __str__(self) -> str:
        return f"Commande {self.id} - {self.table.numero_table}"


class CommandeItem(models.Model):
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name="items")
    plat = models.ForeignKey(Plat, on_delete=models.PROTECT, related_name="commande_items")
    quantite = models.PositiveSmallIntegerField(default=1)
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=2)


class Paiement(models.Model):
    commande = models.OneToOneField(Commande, on_delete=models.PROTECT, related_name="paiement")
    montant = models.DecimalField(max_digits=12, decimal_places=2)
    date_paiement = models.DateTimeField(auto_now_add=True)
    valide_par = models.ForeignKey(User, on_delete=models.PROTECT, related_name="paiements_valides")


class Caisse(models.Model):
    solde_actuel = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    def __str__(self) -> str:
        return f"Caisse - {self.solde_actuel}"


class Depense(models.Model):
    motif = models.CharField(max_length=255)
    montant = models.DecimalField(max_digits=12, decimal_places=2)
    date = models.DateField()
    cree_par = models.ForeignKey(User, on_delete=models.PROTECT, related_name="depenses")
    cree_le = models.DateTimeField(auto_now_add=True)
