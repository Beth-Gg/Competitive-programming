from rest_framework import serializers
from .models import SixMonthData, AnnualData, AnnualChildrenStatus, AnnualSelfHelpGroupData

class SixMonthDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = SixMonthData
        fields = "__all__"

    def validate(self, data):
        active_iga = data.get('active_iga')
        iga_activity_code = data.get('iga_activity_code')
        iga_capital = data.get('iga_capital')
        loan_amount_received_shg = data.get('loan_amount_received_shg') or 0
        loan_amount_from_other_sources = data.get('loan_amount_from_other_sources') or 0
        purpose_of_loan = data.get('purpose_of_loan')

        errors = {}

        if active_iga:
            if not iga_activity_code:
                errors['iga_activity_code'] = 'iga_activity_code is required when active_iga is true.'
            if not iga_capital:
                errors['iga_capital'] = 'iga_capital is required when active_iga is true.'

        if (loan_amount_received_shg != 0 or loan_amount_from_other_sources != 0) and not purpose_of_loan:
            errors['purpose_of_loan'] = 'purpose_of_loan cannot be null if loan amounts are provided.'

        if errors:
            raise serializers.ValidationError(errors)

        return data

class AnnualDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnnualData
        fields = "__all__"

class AnnualChildrenStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnnualChildrenStatus
        fields = "__all__"

class AnnualSelfHelpGroupDataSerializer(serializers.ModelSerializer):
    class Meta:
        model = AnnualSelfHelpGroupData
        fields = "__all__"
