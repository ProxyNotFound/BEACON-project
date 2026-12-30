from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User

from apps.core.models import Ambulance, EmergencyRequest, Location


class BeaconLoginForm(AuthenticationForm):
    """Django AuthenticationForm accepting Username or Email + Remember Me."""

    username = forms.CharField(
        max_length=254,
        label="Username atau Email",
        widget=forms.TextInput(
            attrs={
                "class": "form-input",
                "placeholder": "Masukkan username atau email",
                "autocomplete": "username",
                "autofocus": True,
            }
        ),
    )
    remember_me = forms.BooleanField(
        required=False,
        initial=True,
        label="Ingat saya",
        widget=forms.CheckboxInput(attrs={"class": "auth-checkbox"}),
    )


class RegistrationForm(forms.Form):
    full_name = forms.CharField(
        max_length=150,
        label="Nama Lengkap",
        widget=forms.TextInput(
            attrs={
                "class": "form-input",
                "placeholder": "Masukkan nama lengkap Anda",
                "autocomplete": "name",
            }
        ),
    )
    username = forms.CharField(
        max_length=150,
        label="Username",
        widget=forms.TextInput(
            attrs={
                "class": "form-input",
                "placeholder": "Pilih username unik",
                "autocomplete": "username",
            }
        ),
    )
    email = forms.EmailField(
        max_length=254,
        label="Email",
        widget=forms.EmailInput(
            attrs={
                "class": "form-input",
                "placeholder": "nama@contoh.com",
                "autocomplete": "email",
            }
        ),
    )
    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-input",
                "placeholder": "Minimal 8 karakter",
                "autocomplete": "new-password",
                "id": "id_password1",
            }
        ),
    )
    password2 = forms.CharField(
        label="Konfirmasi Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "class": "form-input",
                "placeholder": "Ulangi password",
                "autocomplete": "new-password",
                "id": "id_password2",
            }
        ),
    )

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if " " in username:
            raise forms.ValidationError("Username tidak boleh mengandung spasi.")
        if "@" in username:
            raise forms.ValidationError("Username tidak boleh mengandung karakter '@'.")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Username ini sudah digunakan. Silakan pilih username lain.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email ini sudah terdaftar. Gunakan email lain atau login.")
        return email

    def clean(self):
        cleaned = super().clean()
        pw1 = cleaned.get("password1")
        pw2 = cleaned.get("password2")
        if pw1 and pw2 and pw1 != pw2:
            self.add_error("password2", "Konfirmasi password tidak cocok dengan password.")

        if pw1:
            candidate_user = User(
                username=cleaned.get("username", ""),
                email=cleaned.get("email", ""),
                first_name=cleaned.get("full_name", ""),
            )
            try:
                password_validation.validate_password(pw1, user=candidate_user)
            except forms.ValidationError as exc:
                self.add_error("password1", exc)

        return cleaned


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
