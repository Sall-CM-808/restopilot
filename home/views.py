from decimal import Decimal
from datetime import date, timedelta, datetime
import json

from django.shortcuts import render, redirect, get_object_or_404
from django.http import HttpResponse
from django.contrib import messages
from django.db import transaction
from django.db.models import Sum, Count
from django.db.models.functions import TruncDate

from home.forms import LoginForm, RegistrationForm, UserPasswordChangeForm, UserPasswordResetForm, UserSetPasswordForm
from django.contrib.auth.views import LoginView, PasswordChangeView, PasswordResetView, PasswordResetConfirmView
from django.contrib.auth import logout

from django.views.generic import CreateView

from django.contrib.auth.decorators import login_required

from home.rbac import role_required, superuser_required
from home.forms import PlatForm, TableRestaurantForm, UserForm, UserCreateForm, DepenseForm
from home.models import Plat, Panier, PanierItem, Commande, CommandeItem, TableRestaurant, User, Paiement, Caisse, Depense
from home.exports import render_to_pdf, render_to_excel, render_table_pdf

# Create your views here.

def index(request):
    user = request.user
    if getattr(user, "is_authenticated", False):
        if getattr(user, "is_superuser", False):
            # === KPIs ===
            today = date.today()
            yesterday = today - timedelta(days=1)
            
            # Recettes aujourd'hui
            recettes_today = Paiement.objects.filter(
                date_paiement__date=today
            ).aggregate(total=Sum('montant'))['total'] or Decimal('0')
            
            recettes_yesterday = Paiement.objects.filter(
                date_paiement__date=yesterday
            ).aggregate(total=Sum('montant'))['total'] or Decimal('0')
            
            # Commandes en attente
            commandes_en_attente = Commande.objects.filter(statut=Commande.Statut.EN_ATTENTE).count()
            
            # Commandes servies (à encaisser)
            commandes_servies_qs = Commande.objects.filter(statut=Commande.Statut.SERVIE)
            commandes_servies_count = commandes_servies_qs.count()
            commandes_servies_total = commandes_servies_qs.aggregate(total=Sum('montant_total'))['total'] or Decimal('0')
            
            # Solde caisse
            caisse, _ = Caisse.objects.get_or_create(id=1, defaults={'solde_actuel': 0})
            
            # === Graphiques (7 derniers jours) ===
            days_range = 7
            start_date = today - timedelta(days=days_range - 1)
            
            # Recettes par jour
            recettes_par_jour = Paiement.objects.filter(
                date_paiement__date__gte=start_date
            ).annotate(
                jour=TruncDate('date_paiement')
            ).values('jour').annotate(
                total=Sum('montant')
            ).order_by('jour')
            
            # Commandes par jour et statut
            commandes_par_jour = Commande.objects.filter(
                date_commande__date__gte=start_date
            ).annotate(
                jour=TruncDate('date_commande')
            ).values('jour', 'statut').annotate(
                count=Count('id')
            ).order_by('jour')
            
            # Préparer les données pour Chart.js
            chart_labels = [(start_date + timedelta(days=i)).strftime('%d/%m') for i in range(days_range)]
            chart_dates = [(start_date + timedelta(days=i)) for i in range(days_range)]
            
            # Recettes chart data
            recettes_dict = {r['jour']: float(r['total']) for r in recettes_par_jour}
            chart_recettes = [recettes_dict.get(d, 0) for d in chart_dates]
            
            # Commandes chart data par statut
            cmd_dict = {}
            for c in commandes_par_jour:
                jour = c['jour']
                statut = c['statut']
                if jour not in cmd_dict:
                    cmd_dict[jour] = {'EN_ATTENTE': 0, 'SERVIE': 0, 'PAYEE': 0}
                cmd_dict[jour][statut] = c['count']
            
            chart_cmd_attente = [cmd_dict.get(d, {}).get('EN_ATTENTE', 0) for d in chart_dates]
            chart_cmd_servie = [cmd_dict.get(d, {}).get('SERVIE', 0) for d in chart_dates]
            chart_cmd_payee = [cmd_dict.get(d, {}).get('PAYEE', 0) for d in chart_dates]
            
            # === Commandes à traiter (liste) ===
            commandes_a_traiter = Commande.objects.filter(
                statut__in=[Commande.Statut.EN_ATTENTE, Commande.Statut.SERVIE]
            ).select_related('table').order_by('statut', 'date_commande')[:15]
            
            for cmd in commandes_a_traiter:
                cmd.items_list = cmd.items.select_related('plat').all()
            
            # === Tables avec état ===
            all_tables = TableRestaurant.objects.all().order_by('numero_table')
            tables_etat = []
            for table in all_tables:
                cmd_attente = Commande.objects.filter(table=table, statut=Commande.Statut.EN_ATTENTE).count()
                cmd_servie = Commande.objects.filter(table=table, statut=Commande.Statut.SERVIE)
                cmd_servie_count = cmd_servie.count()
                cmd_servie_total = cmd_servie.aggregate(total=Sum('montant_total'))['total'] or Decimal('0')
                
                if cmd_attente > 0:
                    etat = 'en_attente'
                elif cmd_servie_count > 0:
                    etat = 'a_encaisser'
                else:
                    etat = 'libre'
                
                tables_etat.append({
                    'table': table,
                    'etat': etat,
                    'cmd_attente': cmd_attente,
                    'cmd_servie_count': cmd_servie_count,
                    'cmd_servie_total': cmd_servie_total,
                })
            
            # === Stats globales ===
            total_plats = Plat.objects.count()
            plats_disponibles = Plat.objects.filter(disponible=True).count()
            total_users = User.objects.filter(is_superuser=False).count()
            total_tables = TableRestaurant.objects.count()
            
            context = {
                'parent': 'pages',
                'segment': 'index',
                # KPIs
                'recettes_today': recettes_today,
                'recettes_yesterday': recettes_yesterday,
                'commandes_en_attente': commandes_en_attente,
                'commandes_servies_count': commandes_servies_count,
                'commandes_servies_total': commandes_servies_total,
                'caisse': caisse,
                # Charts data (JSON)
                'chart_labels': json.dumps(chart_labels),
                'chart_recettes': json.dumps(chart_recettes),
                'chart_cmd_attente': json.dumps(chart_cmd_attente),
                'chart_cmd_servie': json.dumps(chart_cmd_servie),
                'chart_cmd_payee': json.dumps(chart_cmd_payee),
                # Operations
                'commandes_a_traiter': commandes_a_traiter,
                'tables_etat': tables_etat,
                # Stats
                'total_plats': total_plats,
                'plats_disponibles': plats_disponibles,
                'total_users': total_users,
                'total_tables': total_tables,
            }
            return render(request, 'pages/superuser_dashboard.html', context)

        role = getattr(user, "role", None)
        if role == "RTABLE":
            return redirect("/tablet/")
        if role == "RSERVENT":
            return redirect("/dashboard/serveur/")
        if role == "RCOMPTABLE":
            return redirect("/dashboard/comptable/")
        if role == "RCUISINIER":
            return redirect("/dashboard/cuisine/")

    return redirect("/accounts/login/")


def login_redirect(request):
    return redirect('/accounts/login/')


def healthz(request):
    return HttpResponse('ok')


@role_required(["RTABLE"])
def tablet_home(request):
    user = request.user
    try:
        table = user.table_restaurant
    except TableRestaurant.DoesNotExist:
        messages.error(request, "Aucune table associée à ce compte.")
        return render(request, 'pages/tablet.html', {'plats': [], 'panier': None, 'commandes': [], 'table': None})

    plats = Plat.objects.filter(disponible=True)
    panier = Panier.objects.filter(table=table, actif=True).first()
    
    # Toutes les commandes de la table (y compris payées pour historique)
    commandes = Commande.objects.filter(table=table).order_by('-date_commande')[:15]
    for cmd in commandes:
        cmd.items_list = cmd.items.select_related('plat').all()

    panier_total = Decimal('0')
    panier_count = 0
    if panier:
        for item in panier.items.all():
            item.sous_total = item.prix_unitaire * item.quantite
            panier_total += item.sous_total
            panier_count += item.quantite

    # KPIs
    commandes_en_attente = Commande.objects.filter(table=table, statut=Commande.Statut.EN_ATTENTE).count()
    commandes_servies = Commande.objects.filter(table=table, statut=Commande.Statut.SERVIE)
    commandes_servies_count = commandes_servies.count()
    total_a_payer = commandes_servies.aggregate(total=Sum('montant_total'))['total'] or Decimal('0')
    commandes_payees_count = Commande.objects.filter(table=table, statut=Commande.Statut.PAYEE).count()

    context = {
        'table': table,
        'plats': plats,
        'panier': panier,
        'panier_total': panier_total,
        'panier_count': panier_count,
        'commandes': commandes,
        # KPIs
        'commandes_en_attente': commandes_en_attente,
        'commandes_servies_count': commandes_servies_count,
        'total_a_payer': total_a_payer,
        'commandes_payees_count': commandes_payees_count,
    }
    return render(request, 'pages/tablet.html', context)


@role_required(["RTABLE"])
def tablet_add_to_cart(request, plat_id):
    if request.method != 'POST':
        return redirect('tablet_home')

    user = request.user
    try:
        table = user.table_restaurant
    except TableRestaurant.DoesNotExist:
        messages.error(request, "Aucune table associée.")
        return redirect('tablet_home')

    plat = get_object_or_404(Plat, id=plat_id, disponible=True)
    quantite = int(request.POST.get('quantite', 1))
    if quantite < 1:
        quantite = 1
    if quantite > 10:
        quantite = 10

    panier, _ = Panier.objects.get_or_create(table=table, actif=True)

    item, created = PanierItem.objects.get_or_create(
        panier=panier,
        plat=plat,
        defaults={'quantite': quantite, 'prix_unitaire': plat.prix_unitaire}
    )
    if not created:
        item.quantite = min(item.quantite + quantite, 10)
        item.save()

    messages.success(request, f"{plat.nom} ajouté au panier.")
    return redirect('tablet_home')


@role_required(["RTABLE"])
def tablet_remove_from_cart(request, item_id):
    if request.method != 'POST':
        return redirect('tablet_home')

    user = request.user
    try:
        table = user.table_restaurant
    except TableRestaurant.DoesNotExist:
        return redirect('tablet_home')

    item = get_object_or_404(PanierItem, id=item_id, panier__table=table, panier__actif=True)
    item.delete()
    messages.success(request, "Article retiré du panier.")
    return redirect('tablet_home')


@role_required(["RTABLE"])
@transaction.atomic
def tablet_validate_cart(request):
    if request.method != 'POST':
        return redirect('tablet_home')

    user = request.user
    try:
        table = user.table_restaurant
    except TableRestaurant.DoesNotExist:
        messages.error(request, "Aucune table associée.")
        return redirect('tablet_home')

    panier = Panier.objects.filter(table=table, actif=True).first()
    if not panier or panier.items.count() == 0:
        messages.error(request, "Votre panier est vide.")
        return redirect('tablet_home')

    montant_total = Decimal('0')
    for item in panier.items.all():
        montant_total += item.prix_unitaire * item.quantite

    commande = Commande.objects.create(
        table=table,
        montant_total=montant_total,
        statut=Commande.Statut.EN_ATTENTE
    )

    for item in panier.items.all():
        CommandeItem.objects.create(
            commande=commande,
            plat=item.plat,
            quantite=item.quantite,
            prix_unitaire=item.prix_unitaire
        )

    panier.actif = False
    panier.save()

    messages.success(request, f"Commande #{commande.id} créée avec succès!")
    return redirect('tablet_home')


@role_required(["RTABLE"])
@transaction.atomic
def tablet_pay_commande(request, commande_id):
    """Paiement autonome côté table - uniquement pour commandes SERVIE."""
    if request.method != 'POST':
        return redirect('tablet_home')

    user = request.user
    try:
        table = user.table_restaurant
    except TableRestaurant.DoesNotExist:
        messages.error(request, "Aucune table associée.")
        return redirect('tablet_home')

    commande = get_object_or_404(Commande, id=commande_id, table=table)
    
    if commande.statut != Commande.Statut.SERVIE:
        messages.error(request, "Cette commande ne peut pas être payée (statut invalide).")
        return redirect('tablet_home')

    Paiement.objects.create(
        commande=commande,
        montant=commande.montant_total,
        valide_par=user
    )
    commande.statut = Commande.Statut.PAYEE
    commande.save()

    caisse, _ = Caisse.objects.get_or_create(id=1, defaults={'solde_actuel': 0})
    caisse.solde_actuel += commande.montant_total
    caisse.save()

    messages.success(request, f"Paiement de {commande.montant_total} GNF effectué pour la commande #{commande.id}.")
    return redirect('tablet_home')


@role_required(["RCUISINIER"])
def cuisine_plats(request):
    commandes = Commande.objects.filter(statut=Commande.Statut.EN_ATTENTE).order_by('date_commande')
    for cmd in commandes:
        cmd.items_list = cmd.items.select_related('plat').all()
    context = {
        'parent': 'pages',
        'segment': 'cuisine',
        'commandes': commandes,
    }
    return render(request, 'pages/cuisine.html', context)


@role_required(["RCUISINIER"])
def cuisine_mark_served(request, commande_id):
    if request.method != 'POST':
        return redirect('cuisine_plats')
    commande = get_object_or_404(Commande, id=commande_id, statut=Commande.Statut.EN_ATTENTE)
    commande.statut = Commande.Statut.SERVIE
    commande.save()
    messages.success(request, f"Commande #{commande.id} marquée comme servie.")
    return redirect('cuisine_plats')

@role_required(["RSERVENT"])
def tables(request):
    all_tables = TableRestaurant.objects.all().order_by('numero_table')
    tables_data = []
    for table in all_tables:
        commandes_servies = Commande.objects.filter(table=table, statut=Commande.Statut.SERVIE).order_by('date_commande')
        total_a_payer = sum(c.montant_total for c in commandes_servies)
        tables_data.append({
            'table': table,
            'commandes_servies': commandes_servies,
            'total_a_payer': total_a_payer,
        })
    context = {
        'parent': 'pages',
        'segment': 'tables',
        'tables_data': tables_data,
    }
    return render(request, 'pages/serveur_tables.html', context)


@role_required(["RSERVENT"])
@transaction.atomic
def serveur_encaisser(request, table_id):
    if request.method != 'POST':
        return redirect('tables')
    
    table = get_object_or_404(TableRestaurant, id=table_id)
    commandes_servies = Commande.objects.filter(table=table, statut=Commande.Statut.SERVIE)
    
    if not commandes_servies.exists():
        messages.error(request, "Aucune commande à encaisser pour cette table.")
        return redirect('tables')
    
    total = sum(c.montant_total for c in commandes_servies)
    
    caisse, _ = Caisse.objects.get_or_create(id=1, defaults={'solde_actuel': 0})
    
    for commande in commandes_servies:
        Paiement.objects.create(
            commande=commande,
            montant=commande.montant_total,
            valide_par=request.user
        )
        commande.statut = Commande.Statut.PAYEE
        commande.save()
    
    caisse.solde_actuel += total
    caisse.save()
    
    messages.success(request, f"Encaissement de {total} GNF effectué pour {table.numero_table}.")
    return redirect('tables')

@role_required(["RCOMPTABLE"])
def billing(request):
    caisse, _ = Caisse.objects.get_or_create(id=1, defaults={'solde_actuel': 0})
    depenses = Depense.objects.all().order_by('-date', '-cree_le')[:20]
    paiements_recents = Paiement.objects.all().order_by('-date_paiement')[:10]
    
    total_depenses = sum(d.montant for d in Depense.objects.all())
    total_recettes = sum(p.montant for p in Paiement.objects.all())
    
    context = {
        'parent': 'pages',
        'segment': 'billing',
        'caisse': caisse,
        'depenses': depenses,
        'paiements_recents': paiements_recents,
        'total_depenses': total_depenses,
        'total_recettes': total_recettes,
    }
    return render(request, 'pages/comptable.html', context)


# =============================================================================
# DASHBOARDS PAR ROLE (design identique superuser)
# =============================================================================

@role_required(["RCOMPTABLE"])
def dashboard_comptable(request):
    """Dashboard Comptable - meme design que superuser, donnees finance."""
    today = date.today()
    days_range = 7
    start_date = today - timedelta(days=days_range - 1)
    
    caisse, _ = Caisse.objects.get_or_create(id=1, defaults={'solde_actuel': 0})
    
    recettes_today = Paiement.objects.filter(date_paiement__date=today).aggregate(total=Sum('montant'))['total'] or Decimal('0')
    depenses_today = Depense.objects.filter(date=today).aggregate(total=Sum('montant'))['total'] or Decimal('0')
    total_recettes = Paiement.objects.aggregate(total=Sum('montant'))['total'] or Decimal('0')
    total_depenses = Depense.objects.aggregate(total=Sum('montant'))['total'] or Decimal('0')
    
    recettes_par_jour = Paiement.objects.filter(date_paiement__date__gte=start_date).annotate(jour=TruncDate('date_paiement')).values('jour').annotate(total=Sum('montant')).order_by('jour')
    depenses_par_jour = Depense.objects.filter(date__gte=start_date).values('date').annotate(total=Sum('montant')).order_by('date')
    
    chart_labels = [(start_date + timedelta(days=i)).strftime('%d/%m') for i in range(days_range)]
    chart_dates = [(start_date + timedelta(days=i)) for i in range(days_range)]
    
    recettes_dict = {r['jour']: float(r['total']) for r in recettes_par_jour}
    depenses_dict = {d['date']: float(d['total']) for d in depenses_par_jour}
    chart_recettes = [recettes_dict.get(d, 0) for d in chart_dates]
    chart_depenses = [depenses_dict.get(d, 0) for d in chart_dates]
    
    paiements_recents = Paiement.objects.select_related('commande', 'commande__table', 'valide_par').order_by('-date_paiement')[:10]
    depenses_recentes = Depense.objects.select_related('cree_par').order_by('-date', '-cree_le')[:10]
    
    context = {
        'parent': 'pages',
        'segment': 'dashboard_comptable',
        'caisse': caisse,
        'recettes_today': recettes_today,
        'depenses_today': depenses_today,
        'total_recettes': total_recettes,
        'total_depenses': total_depenses,
        'chart_labels': json.dumps(chart_labels),
        'chart_recettes': json.dumps(chart_recettes),
        'chart_depenses': json.dumps(chart_depenses),
        'paiements_recents': paiements_recents,
        'depenses_recentes': depenses_recentes,
    }
    return render(request, 'pages/dashboard_comptable.html', context)


@role_required(["RSERVENT"])
def dashboard_serveur(request):
    """Dashboard Serveur - meme design que superuser, donnees encaissement."""
    today = date.today()
    days_range = 7
    start_date = today - timedelta(days=days_range - 1)
    
    tables_a_encaisser = TableRestaurant.objects.filter(commandes__statut=Commande.Statut.SERVIE).distinct().count()
    montant_a_encaisser = Commande.objects.filter(statut=Commande.Statut.SERVIE).aggregate(total=Sum('montant_total'))['total'] or Decimal('0')
    commandes_servies_today = Commande.objects.filter(statut=Commande.Statut.SERVIE, date_commande__date=today).count()
    paiements_today = Paiement.objects.filter(date_paiement__date=today).aggregate(total=Sum('montant'))['total'] or Decimal('0')
    
    paiements_par_jour = Paiement.objects.filter(date_paiement__date__gte=start_date).annotate(jour=TruncDate('date_paiement')).values('jour').annotate(total=Sum('montant'), count=Count('id')).order_by('jour')
    
    chart_labels = [(start_date + timedelta(days=i)).strftime('%d/%m') for i in range(days_range)]
    chart_dates = [(start_date + timedelta(days=i)) for i in range(days_range)]
    paiements_dict = {p['jour']: {'total': float(p['total']), 'count': p['count']} for p in paiements_par_jour}
    chart_encaissements = [paiements_dict.get(d, {}).get('total', 0) for d in chart_dates]
    chart_nb_encaissements = [paiements_dict.get(d, {}).get('count', 0) for d in chart_dates]
    
    all_tables = TableRestaurant.objects.all().order_by('numero_table')
    tables_data = []
    for table in all_tables:
        commandes_servies = Commande.objects.filter(table=table, statut=Commande.Statut.SERVIE).order_by('date_commande')
        if commandes_servies.exists():
            total_a_payer = sum(c.montant_total for c in commandes_servies)
            tables_data.append({'table': table, 'commandes_servies': commandes_servies, 'total_a_payer': total_a_payer})
    
    derniers_paiements = Paiement.objects.select_related('commande', 'commande__table').order_by('-date_paiement')[:8]
    
    context = {
        'parent': 'pages',
        'segment': 'dashboard_serveur',
        'tables_a_encaisser': tables_a_encaisser,
        'montant_a_encaisser': montant_a_encaisser,
        'commandes_servies_today': commandes_servies_today,
        'paiements_today': paiements_today,
        'chart_labels': json.dumps(chart_labels),
        'chart_encaissements': json.dumps(chart_encaissements),
        'chart_nb_encaissements': json.dumps(chart_nb_encaissements),
        'tables_data': tables_data,
        'derniers_paiements': derniers_paiements,
    }
    return render(request, 'pages/dashboard_serveur.html', context)


@role_required(["RCUISINIER"])
def dashboard_cuisine(request):
    """Dashboard Cuisine - meme design que superuser, donnees production."""
    today = date.today()
    days_range = 7
    start_date = today - timedelta(days=days_range - 1)
    
    commandes_en_attente = Commande.objects.filter(statut=Commande.Statut.EN_ATTENTE).count()
    commandes_servies_today = Commande.objects.filter(statut__in=[Commande.Statut.SERVIE, Commande.Statut.PAYEE], date_commande__date=today).count()
    commandes_payees_today = Commande.objects.filter(statut=Commande.Statut.PAYEE, date_commande__date=today).count()
    
    oldest_cmd = Commande.objects.filter(statut=Commande.Statut.EN_ATTENTE).order_by('date_commande').first()
    if oldest_cmd:
        from django.utils import timezone
        now = timezone.now()
        temps_attente_max = int((now - oldest_cmd.date_commande).total_seconds() // 60)
    else:
        temps_attente_max = 0
    
    commandes_par_jour = Commande.objects.filter(date_commande__date__gte=start_date).annotate(jour=TruncDate('date_commande')).values('jour', 'statut').annotate(count=Count('id')).order_by('jour')
    
    chart_labels = [(start_date + timedelta(days=i)).strftime('%d/%m') for i in range(days_range)]
    chart_dates = [(start_date + timedelta(days=i)) for i in range(days_range)]
    
    cmd_dict = {}
    for c in commandes_par_jour:
        jour = c['jour']
        statut = c['statut']
        if jour not in cmd_dict:
            cmd_dict[jour] = {'EN_ATTENTE': 0, 'SERVIE': 0, 'PAYEE': 0}
        cmd_dict[jour][statut] = c['count']
    
    chart_cmd_attente = [cmd_dict.get(d, {}).get('EN_ATTENTE', 0) for d in chart_dates]
    chart_cmd_servie = [cmd_dict.get(d, {}).get('SERVIE', 0) for d in chart_dates]
    chart_cmd_payee = [cmd_dict.get(d, {}).get('PAYEE', 0) for d in chart_dates]
    
    commandes_a_preparer = Commande.objects.filter(statut=Commande.Statut.EN_ATTENTE).select_related('table').order_by('date_commande')[:15]
    for cmd in commandes_a_preparer:
        cmd.items_list = cmd.items.select_related('plat').all()
    
    commandes_servies_recentes = Commande.objects.filter(statut__in=[Commande.Statut.SERVIE, Commande.Statut.PAYEE]).select_related('table').order_by('-date_commande')[:8]
    
    context = {
        'parent': 'pages',
        'segment': 'dashboard_cuisine',
        'commandes_en_attente': commandes_en_attente,
        'commandes_servies_today': commandes_servies_today,
        'commandes_payees_today': commandes_payees_today,
        'temps_attente_max': temps_attente_max,
        'chart_labels': json.dumps(chart_labels),
        'chart_cmd_attente': json.dumps(chart_cmd_attente),
        'chart_cmd_servie': json.dumps(chart_cmd_servie),
        'chart_cmd_payee': json.dumps(chart_cmd_payee),
        'commandes_a_preparer': commandes_a_preparer,
        'commandes_servies_recentes': commandes_servies_recentes,
    }
    return render(request, 'pages/dashboard_cuisine.html', context)


@role_required(["RCOMPTABLE"])
@transaction.atomic
def billing_add_depense(request):
    if request.method == 'POST':
        form = DepenseForm(request.POST)
        if form.is_valid():
            depense = form.save(commit=False)
            depense.cree_par = request.user
            depense.save()
            
            caisse, _ = Caisse.objects.get_or_create(id=1, defaults={'solde_actuel': 0})
            caisse.solde_actuel -= depense.montant
            caisse.save()
            
            messages.success(request, f"Dépense de {depense.montant} GNF enregistrée.")
            return redirect('billing')
    else:
        form = DepenseForm()
    context = {
        'parent': 'pages',
        'segment': 'billing',
        'form': form,
        'title': 'Nouvelle dépense',
    }
    return render(request, 'pages/comptable_depense_form.html', context)

@login_required(login_url="/accounts/login/")
def profile(request):
    user = request.user

    if request.method == "POST" and request.FILES.get("avatar"):
        user.avatar = request.FILES["avatar"]
        user.save(update_fields=["avatar"])
        messages.success(request, "Avatar mis à jour.")
        return redirect("profile")

    table_restaurant = getattr(user, "table_restaurant", None)
    role_display = getattr(user, "get_role_display", lambda: "-")()

    if getattr(user, "is_superuser", False):
        stats = {
            'en_attente': Commande.objects.filter(statut=Commande.Statut.EN_ATTENTE).count(),
            'servie': Commande.objects.filter(statut=Commande.Statut.SERVIE).count(),
            'payee': Commande.objects.filter(statut=Commande.Statut.PAYEE).count(),
        }
    elif table_restaurant is not None:
        stats = {
            'en_attente': Commande.objects.filter(table=table_restaurant, statut=Commande.Statut.EN_ATTENTE).count(),
            'servie': Commande.objects.filter(table=table_restaurant, statut=Commande.Statut.SERVIE).count(),
            'payee': Commande.objects.filter(table=table_restaurant, statut=Commande.Statut.PAYEE).count(),
        }
    else:
        stats = {
            'en_attente': 0,
            'servie': 0,
            'payee': 0,
        }
    stats['total'] = stats['en_attente'] + stats['servie'] + stats['payee']

    context = {
        'parent': 'pages',
        'segment': 'profile',
        'table_restaurant': table_restaurant,
        'role_display': role_display,
        'stats': stats,
    }
    return render(request, 'pages/profile_restopilot.html', context)

# Authentication
class UserLoginView(LoginView):
  template_name = 'accounts/sign-in.html'
  form_class = LoginForm

class UserRegistration(CreateView):
   template_name = 'accounts/sign-up.html'
   form_class = RegistrationForm
   success_url = "/accounts/login/"

def logout_view(request):
  logout(request)
  return redirect('/accounts/login/')

class UserPasswordResetView(PasswordResetView):
  template_name = 'accounts/password_reset.html'
  form_class = UserPasswordResetForm

class UserPasswordResetConfirmView(PasswordResetConfirmView):
  template_name = 'accounts/password_reset_confirm.html'
  form_class = UserSetPasswordForm

class UserPasswordChangeView(PasswordChangeView):
  template_name = 'accounts/password_change.html'
  form_class = UserPasswordChangeForm


# =============================================================================
# BACKOFFICE - Plats
# =============================================================================

@superuser_required()
def backoffice_plats_list(request):
    plats = Plat.objects.all().order_by('-id')
    context = {
        'parent': 'backoffice',
        'segment': 'plats',
        'plats': plats,
    }
    return render(request, 'backoffice/plats_list.html', context)


@superuser_required()
def backoffice_plats_create(request):
    if request.method == 'POST':
        form = PlatForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            messages.success(request, "Plat créé avec succès.")
            return redirect('backoffice_plats_list')
    else:
        form = PlatForm()
    context = {
        'parent': 'backoffice',
        'segment': 'plats',
        'form': form,
        'title': 'Nouveau plat',
    }
    return render(request, 'backoffice/plats_form.html', context)


@superuser_required()
def backoffice_plats_edit(request, plat_id):
    plat = get_object_or_404(Plat, id=plat_id)
    if request.method == 'POST':
        form = PlatForm(request.POST, request.FILES, instance=plat)
        if form.is_valid():
            form.save()
            messages.success(request, "Plat modifié avec succès.")
            return redirect('backoffice_plats_list')
    else:
        form = PlatForm(instance=plat)
    context = {
        'parent': 'backoffice',
        'segment': 'plats',
        'form': form,
        'title': f'Modifier: {plat.nom}',
        'plat': plat,
    }
    return render(request, 'backoffice/plats_form.html', context)


@superuser_required()
def backoffice_plats_toggle(request, plat_id):
    plat = get_object_or_404(Plat, id=plat_id)
    plat.disponible = not plat.disponible
    plat.save()
    status = "disponible" if plat.disponible else "indisponible"
    messages.success(request, f"{plat.nom} est maintenant {status}.")
    return redirect('backoffice_plats_list')


@superuser_required()
def backoffice_plats_delete(request, plat_id):
    plat = get_object_or_404(Plat, id=plat_id)
    if request.method == 'POST':
        nom = plat.nom
        plat.delete()
        messages.success(request, f"Plat '{nom}' supprimé.")
    return redirect('backoffice_plats_list')


# =============================================================================
# BACKOFFICE - Tables
# =============================================================================

@superuser_required()
def backoffice_tables_list(request):
    tables = TableRestaurant.objects.all().order_by('numero_table')
    context = {
        'parent': 'backoffice',
        'segment': 'bo_tables',
        'tables': tables,
    }
    return render(request, 'backoffice/tables_list.html', context)


@superuser_required()
def backoffice_tables_create(request):
    if request.method == 'POST':
        form = TableRestaurantForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Table créée avec succès.")
            return redirect('backoffice_tables_list')
    else:
        form = TableRestaurantForm()
    context = {
        'parent': 'backoffice',
        'segment': 'bo_tables',
        'form': form,
        'title': 'Nouvelle table',
    }
    return render(request, 'backoffice/tables_form.html', context)


@superuser_required()
def backoffice_tables_edit(request, table_id):
    table = get_object_or_404(TableRestaurant, id=table_id)
    if request.method == 'POST':
        form = TableRestaurantForm(request.POST, instance=table)
        if form.is_valid():
            form.save()
            messages.success(request, "Table modifiée avec succès.")
            return redirect('backoffice_tables_list')
    else:
        form = TableRestaurantForm(instance=table)
    context = {
        'parent': 'backoffice',
        'segment': 'bo_tables',
        'form': form,
        'title': f'Modifier: {table.numero_table}',
        'table': table,
    }
    return render(request, 'backoffice/tables_form.html', context)


@superuser_required()
def backoffice_tables_delete(request, table_id):
    table = get_object_or_404(TableRestaurant, id=table_id)
    if request.method == 'POST':
        numero = table.numero_table
        table.delete()
        messages.success(request, f"Table '{numero}' supprimée.")
    return redirect('backoffice_tables_list')


# =============================================================================
# BACKOFFICE - Users
# =============================================================================

@superuser_required()
def backoffice_users_list(request):
    users = User.objects.filter(is_superuser=False).order_by('username')
    context = {
        'parent': 'backoffice',
        'segment': 'bo_users',
        'users': users,
    }
    return render(request, 'backoffice/users_list.html', context)


@superuser_required()
def backoffice_users_create(request):
    if request.method == 'POST':
        form = UserCreateForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Utilisateur créé avec succès.")
            return redirect('backoffice_users_list')
    else:
        form = UserCreateForm()
    context = {
        'parent': 'backoffice',
        'segment': 'bo_users',
        'form': form,
        'title': 'Nouvel utilisateur',
    }
    return render(request, 'backoffice/users_form.html', context)


@superuser_required()
def backoffice_users_edit(request, user_id):
    user_obj = get_object_or_404(User, id=user_id, is_superuser=False)
    if request.method == 'POST':
        form = UserForm(request.POST, instance=user_obj)
        if form.is_valid():
            form.save()
            messages.success(request, "Utilisateur modifié avec succès.")
            return redirect('backoffice_users_list')
    else:
        form = UserForm(instance=user_obj)
    context = {
        'parent': 'backoffice',
        'segment': 'bo_users',
        'form': form,
        'title': f'Modifier: {user_obj.username}',
        'user_obj': user_obj,
    }
    return render(request, 'backoffice/users_form.html', context)


@superuser_required()
def backoffice_users_delete(request, user_id):
    user_obj = get_object_or_404(User, id=user_id, is_superuser=False)
    if request.method == 'POST':
        username = user_obj.username
        user_obj.delete()
        messages.success(request, f"Utilisateur '{username}' supprimé.")
    return redirect('backoffice_users_list')


# =============================================================================
# SUPERUSER - Actions directes depuis dashboard
# =============================================================================

@superuser_required()
def superuser_mark_served(request, commande_id):
    if request.method != 'POST':
        return redirect('index')
    commande = get_object_or_404(Commande, id=commande_id, statut=Commande.Statut.EN_ATTENTE)
    commande.statut = Commande.Statut.SERVIE
    commande.save()
    messages.success(request, f"Commande #{commande.id} marquée comme servie.")
    return redirect('index')


@superuser_required()
@transaction.atomic
def superuser_encaisser(request, commande_id):
    if request.method != 'POST':
        return redirect('index')
    
    commande = get_object_or_404(Commande, id=commande_id, statut=Commande.Statut.SERVIE)
    
    caisse, _ = Caisse.objects.get_or_create(id=1, defaults={'solde_actuel': 0})
    
    Paiement.objects.create(
        commande=commande,
        montant=commande.montant_total,
        valide_par=request.user
    )
    commande.statut = Commande.Statut.PAYEE
    commande.save()
    
    caisse.solde_actuel += commande.montant_total
    caisse.save()
    
    messages.success(request, f"Commande #{commande.id} encaissée ({commande.montant_total} GNF).")
    return redirect('index')


# =============================================================================
# EXPORTS - Print / PDF / Excel
# =============================================================================

def _parse_date_range(request):
    """Parse date_from et date_to depuis les query params."""
    date_from_str = request.GET.get('from')
    date_to_str = request.GET.get('to')
    
    date_from = None
    date_to = None
    
    if date_from_str:
        try:
            date_from = datetime.strptime(date_from_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    if date_to_str:
        try:
            date_to = datetime.strptime(date_to_str, '%Y-%m-%d').date()
        except ValueError:
            pass
    
    return date_from, date_to


# --- Dépenses ---
@role_required(["RCOMPTABLE"])
def print_depenses(request):
    """Page HTML pour impression des dépenses."""
    date_from, date_to = _parse_date_range(request)
    
    depenses = Depense.objects.all().order_by('-date')
    if date_from:
        depenses = depenses.filter(date__gte=date_from)
    if date_to:
        depenses = depenses.filter(date__lte=date_to)
    
    total_depenses = sum(d.montant for d in depenses)
    
    context = {
        'depenses': depenses,
        'total_depenses': total_depenses,
        'date_from': date_from,
        'date_to': date_to,
    }
    return render(request, 'print/list_depenses.html', context)


@role_required(["RCOMPTABLE"])
def export_depenses_pdf(request):
    """Export PDF des dépenses."""
    date_from, date_to = _parse_date_range(request)
    
    depenses = Depense.objects.all().order_by('-date')
    if date_from:
        depenses = depenses.filter(date__gte=date_from)
    if date_to:
        depenses = depenses.filter(date__lte=date_to)
    
    total_depenses = sum(d.montant for d in depenses)
    
    headers = ["Date", "Motif", "Créé par", "Montant (GNF)"]
    rows = [[
        d.date.strftime('%d/%m/%Y'),
        d.motif,
        d.cree_par.username,
        f"-{d.montant}"
    ] for d in depenses]
    meta = []
    if date_from or date_to:
        meta.append(f"Période: {date_from or '-'} → {date_to or '-'}")
    meta.append(f"Total: -{total_depenses} GNF")
    return render_table_pdf("Liste des Dépenses", meta, headers, rows, "depenses.pdf")


@role_required(["RCOMPTABLE"])
def export_depenses_xlsx(request):
    """Export Excel des dépenses."""
    date_from, date_to = _parse_date_range(request)
    
    depenses = Depense.objects.all().order_by('-date')
    if date_from:
        depenses = depenses.filter(date__gte=date_from)
    if date_to:
        depenses = depenses.filter(date__lte=date_to)
    
    data = []
    for d in depenses:
        data.append({
            'date': d.date.strftime('%d/%m/%Y'),
            'motif': d.motif,
            'cree_par': d.cree_par.username,
            'montant': float(d.montant),
        })
    
    columns = [
        ('Date', 'date'),
        ('Motif', 'motif'),
        ('Créé par', 'cree_par'),
        ('Montant (GNF)', 'montant'),
    ]
    
    return render_to_excel(data, columns, 'depenses.xlsx', 'Dépenses', 'Liste des Dépenses')


# --- Paiements ---
@role_required(["RCOMPTABLE"])
def print_paiements(request):
    """Page HTML pour impression des paiements."""
    date_from, date_to = _parse_date_range(request)
    
    paiements = Paiement.objects.all().order_by('-date_paiement')
    if date_from:
        paiements = paiements.filter(date_paiement__date__gte=date_from)
    if date_to:
        paiements = paiements.filter(date_paiement__date__lte=date_to)
    
    total_paiements = sum(p.montant for p in paiements)
    
    context = {
        'paiements': paiements,
        'total_paiements': total_paiements,
        'date_from': date_from,
        'date_to': date_to,
    }
    return render(request, 'print/list_paiements.html', context)


@role_required(["RCOMPTABLE"])
def export_paiements_pdf(request):
    """Export PDF des paiements."""
    date_from, date_to = _parse_date_range(request)
    
    paiements = Paiement.objects.all().order_by('-date_paiement')
    if date_from:
        paiements = paiements.filter(date_paiement__date__gte=date_from)
    if date_to:
        paiements = paiements.filter(date_paiement__date__lte=date_to)
    
    total_paiements = sum(p.montant for p in paiements)
    
    headers = ["Date", "Commande", "Table", "Validé par", "Montant (GNF)"]
    rows = [[
        p.date_paiement.strftime('%d/%m/%Y %H:%M'),
        f"#{p.commande.id}",
        p.commande.table.numero_table,
        p.valide_par.username,
        f"+{p.montant}"
    ] for p in paiements]
    meta = []
    if date_from or date_to:
        meta.append(f"Période: {date_from or '-'} → {date_to or '-'}")
    meta.append(f"Total: +{total_paiements} GNF")
    return render_table_pdf("Liste des Paiements", meta, headers, rows, "paiements.pdf")


@role_required(["RCOMPTABLE"])
def export_paiements_xlsx(request):
    """Export Excel des paiements."""
    date_from, date_to = _parse_date_range(request)
    
    paiements = Paiement.objects.all().order_by('-date_paiement')
    if date_from:
        paiements = paiements.filter(date_paiement__date__gte=date_from)
    if date_to:
        paiements = paiements.filter(date_paiement__date__lte=date_to)
    
    data = []
    for p in paiements:
        data.append({
            'date': p.date_paiement.strftime('%d/%m/%Y %H:%M'),
            'commande': f"#{p.commande.id}",
            'table': p.commande.table.numero_table,
            'valide_par': p.valide_par.username,
            'montant': float(p.montant),
        })
    
    columns = [
        ('Date', 'date'),
        ('Commande', 'commande'),
        ('Table', 'table'),
        ('Validé par', 'valide_par'),
        ('Montant (GNF)', 'montant'),
    ]
    
    return render_to_excel(data, columns, 'paiements.xlsx', 'Paiements', 'Liste des Paiements')


# --- Rapport Ventes (agrégé par jour) ---
@role_required(["RCOMPTABLE"])
def print_rapport_ventes(request):
    """Page HTML pour impression du rapport des ventes."""
    date_from, date_to = _parse_date_range(request)
    
    if not date_from:
        date_from = date.today() - timedelta(days=30)
    if not date_to:
        date_to = date.today()
    
    paiements = Paiement.objects.filter(
        date_paiement__date__gte=date_from,
        date_paiement__date__lte=date_to
    )
    
    ventes_par_jour = paiements.annotate(
        jour=TruncDate('date_paiement')
    ).values('jour').annotate(
        total=Sum('montant'),
        count=Count('id')
    ).order_by('jour')
    
    ventes_list = [{'date': v['jour'], 'total': v['total'], 'count': v['count']} for v in ventes_par_jour]
    total_ventes = sum(v['total'] for v in ventes_list) if ventes_list else 0
    total_count = sum(v['count'] for v in ventes_list) if ventes_list else 0
    
    context = {
        'ventes_par_jour': ventes_list,
        'total_ventes': total_ventes,
        'total_count': total_count,
        'date_from': date_from,
        'date_to': date_to,
    }
    return render(request, 'print/rapport_ventes.html', context)


@role_required(["RCOMPTABLE"])
def export_rapport_ventes_pdf(request):
    """Export PDF du rapport des ventes."""
    date_from, date_to = _parse_date_range(request)
    
    if not date_from:
        date_from = date.today() - timedelta(days=30)
    if not date_to:
        date_to = date.today()
    
    paiements = Paiement.objects.filter(
        date_paiement__date__gte=date_from,
        date_paiement__date__lte=date_to
    )
    
    ventes_par_jour = paiements.annotate(
        jour=TruncDate('date_paiement')
    ).values('jour').annotate(
        total=Sum('montant'),
        count=Count('id')
    ).order_by('jour')
    
    ventes_list = [{'date': v['jour'], 'total': v['total'], 'count': v['count']} for v in ventes_par_jour]
    total_ventes = sum(v['total'] for v in ventes_list) if ventes_list else 0
    total_count = sum(v['count'] for v in ventes_list) if ventes_list else 0
    
    headers = ["Date", "Nb Paiements", "Montant (GNF)"]
    rows = [[
        v['date'].strftime('%d/%m/%Y'),
        str(v['count']),
        f"+{v['total']}"
    ] for v in ventes_list]
    meta = [
        f"Période: {date_from} → {date_to}",
        f"Total: +{total_ventes} GNF",
    ]
    return render_table_pdf("Rapport des Ventes", meta, headers, rows, "rapport_ventes.pdf")


@role_required(["RCOMPTABLE"])
def export_rapport_ventes_xlsx(request):
    """Export Excel du rapport des ventes."""
    date_from, date_to = _parse_date_range(request)
    
    if not date_from:
        date_from = date.today() - timedelta(days=30)
    if not date_to:
        date_to = date.today()
    
    paiements = Paiement.objects.filter(
        date_paiement__date__gte=date_from,
        date_paiement__date__lte=date_to
    )
    
    ventes_par_jour = paiements.annotate(
        jour=TruncDate('date_paiement')
    ).values('jour').annotate(
        total=Sum('montant'),
        count=Count('id')
    ).order_by('jour')
    
    data = []
    for v in ventes_par_jour:
        data.append({
            'date': v['jour'].strftime('%d/%m/%Y'),
            'count': v['count'],
            'total': float(v['total']),
        })
    
    columns = [
        ('Date', 'date'),
        ('Nb Paiements', 'count'),
        ('Montant (GNF)', 'total'),
    ]
    
    return render_to_excel(data, columns, 'rapport_ventes.xlsx', 'Ventes', f'Rapport des Ventes ({date_from} - {date_to})')


# --- Backoffice: Tables ---
@superuser_required()
def print_tables(request):
    """Page HTML pour impression des tables."""
    tables = TableRestaurant.objects.all().order_by('numero_table')
    context = {'tables': tables}
    return render(request, 'print/list_tables.html', context)


@superuser_required()
def export_tables_pdf(request):
    """Export PDF des tables."""
    tables = TableRestaurant.objects.all().order_by('numero_table')
    headers = ["Numéro", "Places", "Utilisateur"]
    rows = [[t.numero_table, str(t.nombre_places), t.utilisateur.username] for t in tables]
    meta = [f"Nombre de tables: {tables.count()}"]
    return render_table_pdf("Liste des Tables", meta, headers, rows, "tables.pdf")


@superuser_required()
def export_tables_xlsx(request):
    """Export Excel des tables."""
    tables = TableRestaurant.objects.all().order_by('numero_table')
    
    data = []
    for t in tables:
        data.append({
            'numero': t.numero_table,
            'places': t.nombre_places,
            'utilisateur': t.utilisateur.username,
        })
    
    columns = [
        ('Numéro', 'numero'),
        ('Places', 'places'),
        ('Utilisateur', 'utilisateur'),
    ]
    
    return render_to_excel(data, columns, 'tables.xlsx', 'Tables', 'Liste des Tables')


# --- Backoffice: Plats ---
@superuser_required()
def print_plats(request):
    """Page HTML pour impression des plats."""
    plats = Plat.objects.all().order_by('nom')
    context = {'plats': plats}
    return render(request, 'print/list_plats.html', context)


@superuser_required()
def export_plats_pdf(request):
    """Export PDF des plats."""
    plats = Plat.objects.all().order_by('nom')
    headers = ["Nom", "Prix (GNF)", "Statut"]
    rows = [[p.nom, str(p.prix_unitaire), "Disponible" if p.disponible else "Indisponible"] for p in plats]
    meta = [f"Nombre de plats: {plats.count()}"]
    return render_table_pdf("Liste des Plats", meta, headers, rows, "plats.pdf")


@superuser_required()
def export_plats_xlsx(request):
    """Export Excel des plats."""
    plats = Plat.objects.all().order_by('nom')
    
    data = []
    for p in plats:
        data.append({
            'nom': p.nom,
            'prix': float(p.prix_unitaire),
            'statut': 'Disponible' if p.disponible else 'Indisponible',
        })
    
    columns = [
        ('Nom', 'nom'),
        ('Prix (GNF)', 'prix'),
        ('Statut', 'statut'),
    ]
    
    return render_to_excel(data, columns, 'plats.xlsx', 'Plats', 'Liste des Plats')


# --- Backoffice: Users ---
@superuser_required()
def print_users(request):
    """Page HTML pour impression des utilisateurs."""
    users = User.objects.all().order_by('username')
    context = {'users': users}
    return render(request, 'print/list_users.html', context)


@superuser_required()
def export_users_pdf(request):
    """Export PDF des utilisateurs."""
    users = User.objects.all().order_by('username')
    headers = ["Identifiant", "Rôle", "Statut"]
    rows = [[u.username, u.get_role_display(), "Actif" if u.is_active else "Inactif"] for u in users]
    meta = [f"Nombre d'utilisateurs: {users.count()}"]
    return render_table_pdf("Liste des Utilisateurs", meta, headers, rows, "utilisateurs.pdf")


@superuser_required()
def export_users_xlsx(request):
    """Export Excel des utilisateurs."""
    users = User.objects.all().order_by('username')
    
    data = []
    for u in users:
        data.append({
            'username': u.username,
            'role': u.get_role_display(),
            'statut': 'Actif' if u.is_active else 'Inactif',
        })
    
    columns = [
        ('Identifiant', 'username'),
        ('Rôle', 'role'),
        ('Statut', 'statut'),
    ]
    
    return render_to_excel(data, columns, 'utilisateurs.xlsx', 'Utilisateurs', 'Liste des Utilisateurs')
