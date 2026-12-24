from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.currency.serializers import MoneySerializer

from .models import ManualPaymentAccount, MobileMoneyOperator, Payment, PaymentProof


class PaymentMethodSerializer(serializers.Serializer):
    code = serializers.CharField()
    label = serializers.CharField()
    description = serializers.CharField()
    online = serializers.BooleanField(help_text="False : paiement en espèces à la remise.")
    currencies = serializers.ListField(child=serializers.CharField())


class ManualPaymentAccountSerializer(serializers.ModelSerializer):
    operator_label = serializers.CharField(source="get_operator_display")

    class Meta:
        model = ManualPaymentAccount
        fields = ["operator", "operator_label", "number", "account_name"]


class PaymentProofSerializer(serializers.ModelSerializer):
    status_label = serializers.CharField(source="get_status_display")
    operator_label = serializers.CharField(source="get_operator_display")

    class Meta:
        model = PaymentProof
        fields = ["status", "status_label", "operator", "operator_label", "transaction_reference", "rejection_reason", "created_at"]


class PaymentProofSubmitSerializer(serializers.Serializer):
    operator = serializers.ChoiceField(choices=MobileMoneyOperator.choices)
    transaction_reference = serializers.CharField(max_length=60, help_text="Référence reçue par SMS après l'envoi.")
    sender_phone = serializers.RegexField(
        r"^\+[1-9]\d{7,14}$", required=False, allow_blank=True,
        error_messages={"invalid": "Format international, ex. +243812345678."},
    )
    image = serializers.ImageField(help_text="Capture d'écran du paiement (JPEG, PNG ou WEBP, 5 Mo max).")


class PaymentSerializer(serializers.ModelSerializer):
    method = serializers.CharField(source="provider")
    method_label = serializers.CharField(source="get_provider_display")
    status_label = serializers.CharField(source="get_status_display")
    amount = serializers.SerializerMethodField()
    requires_proof = serializers.SerializerMethodField(help_text="Mobile Money manuel : une capture du paiement est attendue.")
    accounts = serializers.SerializerMethodField(help_text="Numéros DSJPO sur lesquels envoyer le paiement.")
    latest_proof = serializers.SerializerMethodField()

    class Meta:
        model = Payment
        fields = [
            "reference", "method", "method_label", "status", "status_label", "amount",
            "checkout_url", "instructions", "failure_reason", "created_at", "completed_at",
            "requires_proof", "accounts", "latest_proof",
        ]

    def get_requires_proof(self, payment) -> bool:
        from .providers.manual import CODE

        return payment.provider == CODE

    @extend_schema_field(ManualPaymentAccountSerializer(many=True))
    def get_accounts(self, payment):
        from .providers.manual import CODE, active_accounts

        if payment.provider != CODE:
            return []
        return ManualPaymentAccountSerializer(active_accounts(payment.currency), many=True).data

    @extend_schema_field(PaymentProofSerializer(allow_null=True))
    def get_latest_proof(self, payment):
        proof = payment.proofs.order_by("-created_at").first()
        return PaymentProofSerializer(proof).data if proof else None

    @extend_schema_field(MoneySerializer)
    def get_amount(self, payment):
        return {"amount": f"{payment.amount:.2f}", "currency": payment.currency}


class PayOrderSerializer(serializers.Serializer):
    payment_method = serializers.CharField()
