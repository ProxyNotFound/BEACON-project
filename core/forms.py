from django import forms

from core.models import Ambulance, EmergencyRequest, Location


class EmergencyRequestForm(forms.ModelForm):
    class Meta:
        model = EmergencyRequest
        fields = [
            "reporter_name",
            "reporter_phone",
            "summary",
            "description",
            "incident_location",
            "destination_hospital",
            "priority",
        ]
        labels = {
            "reporter_name": "Nama Pelapor",
            "reporter_phone": "Nomor Kontak (Opsional)",
            "summary": "Ringkasan Kejadian",
            "description": "Detail Kondisi & Catatan Lapangan",
            "incident_location": "Lokasi Kejadian",
            "destination_hospital": "Rumah Sakit Tujuan (Opsional)",
            "priority": "Tingkat Prioritas",
        }
        widgets = {
            "reporter_name": forms.TextInput(attrs={"class": "form-input", "placeholder": "Contoh: Nama pelapor"}),
            "reporter_phone": forms.TextInput(attrs={"class": "form-input", "placeholder": "Opsional"}),
            "summary": forms.TextInput(attrs={"class": "form-input", "placeholder": "Contoh: Kecelakaan lalu lintas di koridor utama"}),
            "description": forms.Textarea(attrs={"class": "form-textarea", "rows": 3, "placeholder": "Jelaskan kondisi pasien dan akses lokasi..."}),
            "incident_location": forms.Select(attrs={"class": "form-select"}),
            "destination_hospital": forms.Select(attrs={"class": "form-select"}),
            "priority": forms.Select(attrs={"class": "form-select"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["incident_location"].queryset = Location.objects.order_by("name")
        self.fields["destination_hospital"].queryset = Location.objects.filter(
            location_type=Location.LocationType.HOSPITAL
        ).order_by("name")
        self.fields["destination_hospital"].empty_label = "— Belum ditentukan —"


class RequestStatusForm(forms.Form):
    status = forms.ChoiceField(
        choices=EmergencyRequest.Status.choices,
        label="Ubah Status Permintaan",
        widget=forms.Select(attrs={"class": "form-select"}),
    )


class AmbulanceForm(forms.ModelForm):
    class Meta:
        model = Ambulance
        fields = [
            "unit_code",
            "plate_number",
            "crew_name",
            "equipment_level",
            "status",
            "current_location",
            "notes",
        ]
        labels = {
            "unit_code": "Kode Unit",
            "plate_number": "Nomor Polisi",
            "crew_name": "Tim / Kru Bertugas",
            "equipment_level": "Level Peralatan",
            "status": "Status Kesiapan",
            "current_location": "Lokasi Saat Ini",
            "notes": "Catatan Unit",
        }
        widgets = {
            "unit_code": forms.TextInput(attrs={"class": "form-input", "placeholder": "Contoh: AMB-06"}),
            "plate_number": forms.TextInput(attrs={"class": "form-input", "placeholder": "Contoh: B 9106 SIM"}),
            "crew_name": forms.TextInput(attrs={"class": "form-input", "placeholder": "Contoh: Tim Foxtrot (Simulasi)"}),
            "equipment_level": forms.Select(attrs={"class": "form-select"}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "current_location": forms.Select(attrs={"class": "form-select"}),
            "notes": forms.TextInput(attrs={"class": "form-input", "placeholder": "Catatan tambahan (opsional)"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["current_location"].queryset = Location.objects.order_by("name")

    def clean_status(self):
        status = self.cleaned_data["status"]
        if self.instance.pk and status == Ambulance.Status.AVAILABLE and self.instance.has_active_mission:
            raise forms.ValidationError(
                "Unit tidak dapat diubah menjadi Available selama masih bertugas pada misi aktif."
            )
        return status


class RoutePlannerForm(forms.Form):
    origin = forms.ModelChoiceField(
        queryset=Location.objects.order_by("name"),
        label="Lokasi Awal",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
    destination = forms.ModelChoiceField(
        queryset=Location.objects.order_by("name"),
        label="Lokasi Tujuan",
        widget=forms.Select(attrs={"class": "form-select"}),
    )
