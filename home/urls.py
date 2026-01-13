from django.urls import path
from django.contrib.auth import views as auth_views

from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('login/', views.login_redirect, name='login_redirect'),
    path('tablet/', views.tablet_home, name='tablet_home'),
    path('tablet/add/<int:plat_id>/', views.tablet_add_to_cart, name='tablet_add_to_cart'),
    path('tablet/remove/<int:item_id>/', views.tablet_remove_from_cart, name='tablet_remove_from_cart'),
    path('tablet/validate/', views.tablet_validate_cart, name='tablet_validate_cart'),
    path('tablet/pay/<int:commande_id>/', views.tablet_pay_commande, name='tablet_pay_commande'),
    path('cuisine/plats/', views.cuisine_plats, name='cuisine_plats'),
    path('cuisine/mark-served/<int:commande_id>/', views.cuisine_mark_served, name='cuisine_mark_served'),
    path('tables/', views.tables, name='tables'),
    path('tables/encaisser/<int:table_id>/', views.serveur_encaisser, name='serveur_encaisser'),
    path('billing/', views.billing, name='billing'),
    path('billing/depense/new/', views.billing_add_depense, name='billing_add_depense'),
    path('profile/', views.profile, name='profile'),

    # Backoffice
    path('backoffice/plats/', views.backoffice_plats_list, name='backoffice_plats_list'),
    path('backoffice/plats/new/', views.backoffice_plats_create, name='backoffice_plats_create'),
    path('backoffice/plats/<int:plat_id>/edit/', views.backoffice_plats_edit, name='backoffice_plats_edit'),
    path('backoffice/plats/<int:plat_id>/toggle/', views.backoffice_plats_toggle, name='backoffice_plats_toggle'),
    path('backoffice/plats/<int:plat_id>/delete/', views.backoffice_plats_delete, name='backoffice_plats_delete'),
    path('backoffice/tables/', views.backoffice_tables_list, name='backoffice_tables_list'),
    path('backoffice/tables/new/', views.backoffice_tables_create, name='backoffice_tables_create'),
    path('backoffice/tables/<int:table_id>/edit/', views.backoffice_tables_edit, name='backoffice_tables_edit'),
    path('backoffice/tables/<int:table_id>/delete/', views.backoffice_tables_delete, name='backoffice_tables_delete'),
    path('backoffice/users/', views.backoffice_users_list, name='backoffice_users_list'),
    path('backoffice/users/new/', views.backoffice_users_create, name='backoffice_users_create'),
    path('backoffice/users/<int:user_id>/edit/', views.backoffice_users_edit, name='backoffice_users_edit'),
    path('backoffice/users/<int:user_id>/delete/', views.backoffice_users_delete, name='backoffice_users_delete'),
    
    # Dashboards par rôle
    path('dashboard/comptable/', views.dashboard_comptable, name='dashboard_comptable'),
    path('dashboard/serveur/', views.dashboard_serveur, name='dashboard_serveur'),
    path('dashboard/cuisine/', views.dashboard_cuisine, name='dashboard_cuisine'),
    
    # Superuser actions
    path('superuser/mark-served/<int:commande_id>/', views.superuser_mark_served, name='superuser_mark_served'),
    path('superuser/encaisser/<int:commande_id>/', views.superuser_encaisser, name='superuser_encaisser'),

    # Exports - Print / PDF / Excel
    # Dépenses
    path('print/depenses/', views.print_depenses, name='print_depenses'),
    path('export/depenses.pdf', views.export_depenses_pdf, name='export_depenses_pdf'),
    path('export/depenses.xlsx', views.export_depenses_xlsx, name='export_depenses_xlsx'),
    # Paiements
    path('print/paiements/', views.print_paiements, name='print_paiements'),
    path('export/paiements.pdf', views.export_paiements_pdf, name='export_paiements_pdf'),
    path('export/paiements.xlsx', views.export_paiements_xlsx, name='export_paiements_xlsx'),
    # Rapport Ventes
    path('print/rapport-ventes/', views.print_rapport_ventes, name='print_rapport_ventes'),
    path('export/rapport-ventes.pdf', views.export_rapport_ventes_pdf, name='export_rapport_ventes_pdf'),
    path('export/rapport-ventes.xlsx', views.export_rapport_ventes_xlsx, name='export_rapport_ventes_xlsx'),
    # Tables
    path('print/tables/', views.print_tables, name='print_tables'),
    path('export/tables.pdf', views.export_tables_pdf, name='export_tables_pdf'),
    path('export/tables.xlsx', views.export_tables_xlsx, name='export_tables_xlsx'),
    # Plats
    path('print/plats/', views.print_plats, name='print_plats'),
    path('export/plats.pdf', views.export_plats_pdf, name='export_plats_pdf'),
    path('export/plats.xlsx', views.export_plats_xlsx, name='export_plats_xlsx'),
    # Users
    path('print/users/', views.print_users, name='print_users'),
    path('export/users.pdf', views.export_users_pdf, name='export_users_pdf'),
    path('export/users.xlsx', views.export_users_xlsx, name='export_users_xlsx'),

    # Health check
    path('healthz/', views.healthz, name='healthz'),

    # Authentication
    path('accounts/login/', views.UserLoginView.as_view(), name='login'),
    path('accounts/logout/', views.logout_view, name='logout'),
    path('accounts/password-change/', views.UserPasswordChangeView.as_view(), name='password_change'),
    path('accounts/password-change-done/', auth_views.PasswordChangeDoneView.as_view(
        template_name='accounts/password_change_done.html'
    ), name="password_change_done"),
    path('accounts/password-reset/', views.UserPasswordResetView.as_view(), name='password_reset'),
    path('accounts/password-reset-confirm/<uidb64>/<token>/', 
        views.UserPasswordResetConfirmView.as_view(), name='password_reset_confirm'),
    path('accounts/password-reset-done/', auth_views.PasswordResetDoneView.as_view(
        template_name='accounts/password_reset_done.html'
    ), name='password_reset_done'),
    path('accounts/password-reset-complete/', auth_views.PasswordResetCompleteView.as_view(
        template_name='accounts/password_reset_complete.html'
    ), name='password_reset_complete'),
]
