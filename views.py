from io import BytesIO

import matplotlib
import matplotlib.pyplot as plt
import pandas as pd
from django.db import models
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from .db import billing_collection
from .forms import MedicineForm, SellForm
from .models import Medicine

matplotlib.use('Agg')


SEASON_LABELS = ['Summer', 'Monsoon', 'Post-Monsoon', 'Winter']


def season_for_month(month):
    if 3 <= month <= 5:
        return 'Summer'
    if 6 <= month <= 8:
        return 'Monsoon'
    if 9 <= month <= 11:
        return 'Post-Monsoon'
    return 'Winter'


def load_billing_dataframe():
    docs = list(billing_collection.find())
    if not docs:
        return pd.DataFrame([])

    df = pd.DataFrame(docs)
    if '_id' in df.columns:
        df = df.drop(columns=['_id'])

    df['date'] = pd.to_datetime(df['date'])
    df['season'] = df['date'].dt.month.map(season_for_month)
    return df


def top_medicines_by_season(df):
    if df.empty:
        return {season: [] for season in SEASON_LABELS}

    grouped = (
        df.groupby(['season', 'medicine_name'])
        .agg(total_quantity=('quantity', 'sum'), total_amount=('amount', 'sum'))
        .reset_index()
    )

    top = {}
    for season in SEASON_LABELS:
        season_group = grouped[grouped['season'] == season]
        top[season] = season_group.sort_values('total_quantity', ascending=False).head(5).to_dict('records')
    return top


def sales_totals_by_season(df):
    if df.empty:
        return {season: 0 for season in SEASON_LABELS}

    totals = df.groupby('season').agg(total_quantity=('quantity', 'sum')).reset_index()
    return {season: int(totals.loc[totals['season'] == season, 'total_quantity'].sum()) for season in SEASON_LABELS}


def refill_recommendations(df):
    demand_by_medicine = {}
    if not df.empty:
        demand_by_medicine = df.groupby('medicine_name').agg(total_quantity=('quantity', 'sum')).to_dict()['total_quantity']

    recommendations = []
    for medicine in Medicine.objects.all():
        sold_qty = int(demand_by_medicine.get(medicine.name, 0))
        if medicine.is_expired:
            recommendation = 'Avoid refill (expired)'
        elif medicine.is_low_stock and sold_qty >= 5 and not medicine.is_near_expiry:
            recommendation = 'Refill more (high demand, low stock)'
        elif sold_qty < 5 and medicine.is_near_expiry:
            recommendation = 'Avoid refill (low demand, near expiry)'
        elif medicine.is_low_stock:
            recommendation = 'Refill moderate quantity'
        else:
            recommendation = 'Maintain stock level'

        recommendations.append({
            'medicine': medicine,
            'sold_qty': sold_qty,
            'recommendation': recommendation,
        })

    return recommendations


def home(request):
    medicines = Medicine.objects.all()
    context = {
        'medicine_count': medicines.count(),
        'expired_count': medicines.filter(expiry_date__lt=timezone.localdate()).count(),
        'low_stock_count': medicines.filter(stock__lte=models.F('low_stock_threshold')).count(),
    }
    return render(request, 'home_v2.html', context)


def add_medicine(request):
    if request.method == 'POST':
        form = MedicineForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('home')
    else:
        form = MedicineForm()
    return render(request, 'add.html', {'form': form})


def sell_medicine(request):
    if request.method == 'POST':
        form = SellForm(request.POST)
        if form.is_valid():
            medicine = form.cleaned_data['medicine']
            quantity = form.cleaned_data['quantity']
            patient_name = form.cleaned_data['patient_name']

            if quantity > medicine.stock:
                form.add_error('quantity', 'Not enough stock available.')
            else:
                medicine.stock -= quantity
                medicine.save()

                bill = {
                    'patient_name': patient_name,
                    'medicine_name': medicine.name,
                    'quantity': quantity,
                    'unit_price': float(medicine.price),
                    'amount': float(medicine.price) * quantity,
                    'date': timezone.localtime(),
                }
                billing_collection.insert_one(bill)
                return redirect('dashboard')
    else:
        form = SellForm()

    return render(request, 'sell.html', {'form': form})


def dashboard(request):
    df = load_billing_dataframe()
    season_sales = top_medicines_by_season(df)
    season_totals = sales_totals_by_season(df)
    expired_medicines = Medicine.objects.filter(expiry_date__lt=timezone.localdate())
    near_expiry_medicines = [m for m in Medicine.objects.all() if m.is_near_expiry]
    recommendations = refill_recommendations(df)

    context = {
        'season_sales': season_sales,
        'season_totals': season_totals,
        'expired_medicines': expired_medicines,
        'near_expiry_medicines': near_expiry_medicines,
        'recommendations': recommendations,
        'total_bills': int(df.shape[0]) if not df.empty else 0,
        'total_sales': float(df['amount'].sum()) if not df.empty else 0.0,
    }
    return render(request, 'dashboard.html', context)


def sales_chart(request):
    df = load_billing_dataframe()
    totals = df.groupby('season').agg(total_quantity=('quantity', 'sum')).reindex(SEASON_LABELS).fillna(0)

    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(totals.index, totals['total_quantity'], color=['#4e79a7', '#f28e2b', '#e15759', '#76b7b2'])
    ax.set_title('Seasonal Medicine Sales Quantity')
    ax.set_ylabel('Units Sold')
    ax.set_xlabel('Season')
    ax.grid(axis='y', alpha=0.4)

    buffer = BytesIO()
    fig.tight_layout()
    fig.savefig(buffer, format='png')
    plt.close(fig)
    buffer.seek(0)
    return HttpResponse(buffer.getvalue(), content_type='image/png')

        medicine_collection.insert_one({
            "name": name,
            "price": price,
            "quantity": quantity
        })

        return redirect('home')

    return render(request, 'add.html')