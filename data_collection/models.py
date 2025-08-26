from django.db import models
from cluster_management.models import Member, SelfHelpGroup
from django.contrib.postgres.fields import ArrayField
from WEEMA.models import BaseModel
from django.core.exceptions import ValidationError

class SixMonthData(BaseModel):
    # Choices for IGA Activities
    IGA_CHOICES = [
        ("agriculture", "Agriculture"),
        ("petty_trading", "Petty Trading"),
        ("manufacturing", "Manufacturing"),
        ("service", "Service"),
        ("others", "Others"),
    ]

    # Choices for Loan Received from Other Sources
    LOAN_SOURCE_CHOICES = [
        ("cla", "CLA"),
        ("micro_finance", "Micro-finance"),
        ("bank", "Bank"),
        ("local_money_lenders", "Local Money Lenders"),
        ("others", "Others"),
        ("no_loan_from_other_source", "No Loan From Other Source")
    ]

    # Choices for Purpose of Loan
    PURPOSE_CHOICES = [
        ("iga", "IGA"),
        ("social_events", "Social Events"),
        ("furniture", "Furniture"),
        ("education", "Education"),
        ("business", "Business"),
        ("others", "Others"),
    ]

    # Model Fields
    ## remove the blank=True, null=True from the member field after migrating the database
    member  = models.ForeignKey(Member, blank=True, null=True, on_delete=models.CASCADE, related_name="six_month_members")
    active_iga = models.BooleanField(default=False, verbose_name="Active IGA?")
    iga_activity_code = models.CharField(max_length=50, blank=True, null=True, verbose_name="IGA Activity Code", choices=IGA_CHOICES)
    iga_capital = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True)
    loan_amount_received_shg = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, verbose_name="Loan Amount Received in Period (SHG)")
    loan_source_code = models.CharField(max_length=50, blank=True, null=True, verbose_name="Source (Code)", choices=LOAN_SOURCE_CHOICES)
    loan_amount_from_other_sources = models.DecimalField(max_digits=10, decimal_places=2, blank=True, null=True, verbose_name="Amount from other Source")
    
    purpose_of_loan = models.CharField(max_length=50, choices=PURPOSE_CHOICES)
    approx_monthly_personal_income = models.DecimalField(max_digits=10, decimal_places=2)
    approx_monthly_household_income = models.DecimalField(max_digits=10, decimal_places=2)
    days_diarrhea_children = models.IntegerField()
    days_other_illness_children = models.IntegerField()
    days_diarrhea_others = models.IntegerField()
    days_other_illness_others = models.IntegerField()
    is_active = models.BooleanField(default=True)

    def clean(self):
        # IGA fields required if active_iga is True
        if self.active_iga:
            if not self.iga_activity_code:
                raise ValidationError({'iga_activity_code': 'iga_activity_code is required when active_iga is true.'})
            if not self.iga_capital:
                raise ValidationError({'iga_capital': 'iga_capital is required when active_iga is true.'})

        # purpose_of_loan required if any loan amount is provided
        shg_amount = self.loan_amount_received_shg or 0
        other_amount = self.loan_amount_from_other_sources or 0
        if (shg_amount != 0 or other_amount != 0) and not self.purpose_of_loan:
            raise ValidationError({'purpose_of_loan': 'purpose_of_loan cannot be null if loan amounts are provided.'})

class AnnualData(BaseModel):
    # Choices for Marital Status
    MARITAL_STATUS_CHOICES = [
        ("single", "Single"),
        ("married", "Married"),
        ("divorced", "Divorced"),
        ("widowed", "Widowed"),
    ]

    # Choices for Household and Community Decision Making
    DECISION_MAKING_CHOICES = [
        ("informed", "Informed"),
        ("consulted", "Consulted"),
        ("consent", "Consent"),
    ]

    # Choices for Housing Type
    HOUSING_CHOICES = [
        ("metal_sheet", "Metal Sheet"),
        ("wood", "Wood"),
        ("mud", "Mud"),
        ("bricks", "Bricks"),
        ("concrete", "Concrete"),
        ("others", "Others"),
    ]

    
    # Choices for IGA Activities
    IGA_ACTIVITY_CHOICES = [
        ("agriculture", "Agriculture"),
        ("petty_trading", "Petty Trading"),
        ("manufacturing", "Manufacturing"),
        ("service", "Service"),
        ("others", "Others"),
    ]

    # Choices for Training Received
    TRAINING_RECEIVED_CHOICES = [
        ("shg_concept", "SHG Concept"),
        ("saving_and_credit", "Saving and Credit"),
        ("record_keeping", "Record Keeping"),
        ("facilitation_skill", "Facilitation Skill"),
        ("leadership", "Leadership"),
        ("self_assessment", "Self-Assessment"),
        ("cla_fla_concept", "CLA & FLA Concept"),
    ]
    
    GENDER_CHOICES = [
        ('Male', 'Male'),
        ('Female', 'Female'),
    ]
    
    EDUCATION_LEVEL_CHOICES = [
        ("No literacy","No literacy"),
        ("No formal education but read and write", "No formal education but read and write"),
        ("Completed primary school","Completed primary school"),
        ("Completed secondary school", "Completed secondary school"),
        ("Completed teritiary education" , "Completed teritiary education"),
    ]
    
    FLOOR_MATERIAL_CHOICES = [
        ("mud_dung", "Mud/Dung"),
        ("bamboo_reed", "Bamboo/Reed"),
        ("wood_planks", "Wood planks"),
        ("parquet", "Parquet or polished wood"),
        ("cement_screed", "Cement screed"),
        ("plastic_tiles", "Plastic tiles"),
        ("cement_tiles", "Cement tiles"),
        ("brick_tiles", "Brick tiles"),
        ("ceramic_marble_tiles", "Ceramic/Marble tiles"),
        ("other", "Other"),
    ]

    LIGHT_SOURCE_CHOICES = [
        ("electricity_private", "Electricity meter - Private"),
        ("electricity_shared", "Electricity meter - Shared"),
        ("generator", "Electricity from generator"),
        ("solar", "Solar energy"),
        ("biogas", "Bio-gas"),
        ("flashlight_rechargeable", "Flashlight, Rechargeable battery"),
        ("lamp", "Lantern, Lamp"),
        ("flashlight_regular", "Flashlight, Regular batteries"),
        ("lantern_covered", "Lantern, covered flame"),
        ("lantern_uncovered", "Lantern, uncovered flame"),
        ("candle", "Candle/Wax"),
        ("firewood", "Firewood"),
        ("other", "Other"),
    ]

    HUNGER_SCALE_CHOICES = [
        ("never", "Never"),
        ("rarely", "Rarely"),
        ("sometimes", "Sometimes"),
        ("often", "Often"),
    ]

    YES_NO_CHOICES = [
        ("yes", "Yes"),
        ("no", "No"),
    ]

    YES_NO_NA_CHOICES = [
        ("yes", "Yes"),
        ("no", "No"),
        ("na", "N/A")        
    ]

    DRINKING_WATER_SOURCE_CHOICES = [
        ("piped_compound", "Piped into compound or house"),
        ("community_tap", "Community tap/standpipe"),
        ("protected_spring", "Protected spring"),
        ("unprotected_spring", "Unprotected spring"),
        ("well_protected", "Hand-dug well (protected)"),
        ("well_unprotected", "Hand-dug well (unprotected)"),
        ("rainwater", "Rainwater collection"),
        ("surface_water", "Surface water (river, lake, pond)"),
        ("water_truck", "Water truck/vendor"),
        ("other", "Other"),
    ]

    WATER_DAYS_CHOICES = [
        ("0", "0 days"),
        ("1_3", "1–3 days"),
        ("4_7", "4–7 days"),
        ("more_than_7", "More than 7 days"),
    ]

    WATER_FETCH_TIME_CHOICES = [
        ("lt_30", "Less than 30 minutes"),
        ("30_60", "30–60 minutes"),
        ("gt_60", "More than 1 hour"),
    ]

    WATER_COLLECTOR_CHOICES = [
        ("adult_woman", "Adult woman"),
        ("adult_man", "Adult man"),
        ("girl_under_15", "Girl under 15"),
        ("boy_under_15", "Boy under 15"),
        ("other", "Other"),
    ]
    MPI_SANITATION_CHOICES = [
        ("improved", "Improved"),
        ("shared_improved", "Shared improved"),
        ("unimproved", "Unimproved"),
        ("no_toilet", "No toilet")
    ]
    MPI_FLOORING_CHOICES = [
        ("cement_tile", "Cement/Tile"),
        ("earth_mud", "Earth/Mud") 
    ]
    MPI_COOKING_FUEL_CHOICES = [
        ("electricity_gas", "Electricity/Gas"),
        ("firewood_charcoal_other", "Firewood/Charcoal/Dung/Crop Residue/Other")
    ]
    MPI_ASSET_OWNERSHIP = [
        ("owns_0_or_1", "Owns 0-1 Assets listed"),
        ("owns_2_or_more", "Owns 2 or more")
    ]


    # Model Fields
    member  = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="annual_data_members")
    education_level = models.CharField(max_length=100, choices=EDUCATION_LEVEL_CHOICES, default="No literacy")
    marital_status = models.CharField(max_length=50, choices=MARITAL_STATUS_CHOICES)
    family_size = models.IntegerField()
    household_size = models.IntegerField()
    total_savings = models.DecimalField(max_digits=10, decimal_places=2)
    loan_rounds_taken = models.IntegerField()
    estimated_value_of_household_assets = models.DecimalField(max_digits=15, decimal_places=2)
    mortality_children_under_5 = models.IntegerField()
    mortality_other_household_members = models.IntegerField()
    housing = models.CharField(max_length=50, choices=HOUSING_CHOICES)
    electricity = models.BooleanField(default=False, verbose_name="Electricity?")
    
    #ppi floor_material, tomatoes, potatoes, soap, charcoal
    #ppi fields(already nullable)
    floor_material = models.CharField(max_length=50, choices=FLOOR_MATERIAL_CHOICES, blank=True, null=True)
    main_light_source = models.CharField(max_length=50, choices=LIGHT_SOURCE_CHOICES, blank=True, null=True)

    consumed_tomatoes = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    consumed_potatoes = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    consumed_tea = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    bought_soap = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    bought_charcoal = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)

    hunger_no_food = models.CharField(max_length=10, choices=HUNGER_SCALE_CHOICES, blank=True, null=True)
    hunger_sleep_hungry = models.CharField(max_length=10, choices=HUNGER_SCALE_CHOICES, blank=True, null=True)
    hunger_whole_day_night = models.CharField(max_length=10, choices=HUNGER_SCALE_CHOICES, blank=True, null=True)

    #mpi fields
        #EDUCATION
    mpi_years_of_schooling = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    mpi_school_attendance = models.CharField(max_length=10, choices=YES_NO_NA_CHOICES, blank=True, null=True)
        #HEALTH
    mpi_child_mortality = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    mpi_nutrition = models.CharField(max_length=10, choices=YES_NO_NA_CHOICES, blank=True, null=True)
        #STANDARD OF LIVING
    mpi_electricity = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    mpi_water = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    mpi_sanitation = models.CharField(max_length=50, choices=MPI_SANITATION_CHOICES, blank=True, null=True)
    mpi_flooring = models.CharField(max_length=50, choices=MPI_FLOORING_CHOICES, blank=True, null=True)
    mpi_cooking_fuel = models.CharField(max_length=50, choices=MPI_COOKING_FUEL_CHOICES, blank=True, null=True)
    mpi_asset_ownership = models.CharField(max_length=50, choices=MPI_ASSET_OWNERSHIP, blank=True, null=True)

    # Social Capability 
    confident_public_speaking = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    future_goals = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    participate_household_decisions = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    support_network = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    access_to_resources = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)
    leaders_listen_to_women = models.CharField(max_length=10, choices=YES_NO_CHOICES, blank=True, null=True)

    # Water Services
    main_drinking_water_source = models.CharField(max_length=50, choices=DRINKING_WATER_SOURCE_CHOICES, blank=True, null=True)
    days_without_water = models.CharField(max_length=20, choices=WATER_DAYS_CHOICES, blank=True, null=True)
    time_to_fetch_water = models.CharField(max_length=20, choices=WATER_FETCH_TIME_CHOICES, blank=True, null=True)
    who_collects_water =  ArrayField(models.CharField(max_length=20, choices=WATER_COLLECTOR_CHOICES), default=list,blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Annual Data for Household with {self.members} Members"



class AnnualChildrenStatus(BaseModel):
    # Choices for Gender
    GENDER_CHOICES = [
        ("Male", "Male"),
        ("Female", "Female"),
    ]

    # Choices for School Status
    SCHOOL_STATUS_CHOICES = [
        ("enrolled", "Enrolled"),
        ("not_enrolled", "Not Enrolled"),
        ("dropped_out", "Dropped Out"),
        ("graduated", "Graduated"),
    ]

    # Number of Children
    member  = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="children_of_members")
    number_of_children = models.IntegerField(default=0, verbose_name="Number of Children")

    # Child 1
    child_1_name = models.CharField(max_length=100, null=True, blank=True)
    child_1_gender = models.CharField(max_length=10, choices=GENDER_CHOICES, null=True, blank=True)
    child_1_age = models.IntegerField(null=True, blank=True)
    child_1_school_status = models.CharField(max_length=20, choices=SCHOOL_STATUS_CHOICES, null=True, blank=True)

    # Child 2
    child_2_name = models.CharField(max_length=100, null=True, blank=True)
    child_2_gender = models.CharField(max_length=10, choices=GENDER_CHOICES, null=True, blank=True)
    child_2_age = models.IntegerField(null=True, blank=True)
    child_2_school_status = models.CharField(max_length=20, choices=SCHOOL_STATUS_CHOICES, null=True, blank=True)

    # Child 3
    child_3_name = models.CharField(max_length=100, null=True, blank=True)
    child_3_gender = models.CharField(max_length=10, choices=GENDER_CHOICES, null=True, blank=True)
    child_3_age = models.IntegerField(null=True, blank=True)
    child_3_school_status = models.CharField(max_length=20, choices=SCHOOL_STATUS_CHOICES, null=True, blank=True)

    # Child 4
    child_4_name = models.CharField(max_length=100, null=True, blank=True)
    child_4_gender = models.CharField(max_length=10, choices=GENDER_CHOICES, null=True, blank=True)
    child_4_age = models.IntegerField(null=True, blank=True)
    child_4_school_status = models.CharField(max_length=20, choices=SCHOOL_STATUS_CHOICES, null=True, blank=True)

    # Child 5
    child_5_name = models.CharField(max_length=100, null=True, blank=True)
    child_5_gender = models.CharField(max_length=10, choices=GENDER_CHOICES, null=True, blank=True)
    child_5_age = models.IntegerField(null=True, blank=True)
    child_5_school_status = models.CharField(max_length=20, choices=SCHOOL_STATUS_CHOICES, null=True, blank=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Household with {self.number_of_children} children"



class AnnualSelfHelpGroupData(BaseModel):
    
    # Choices for Training Received
    TRAINING_RECEIVED_CHOICES = [
        ("shg_concept", "SHG Concept"),
        ("saving_and_credit", "Saving and Credit"),
        ("record_keeping", "Record Keeping"),
        ("facilitation_skill", "Facilitation Skill"),
        ("leadership", "Leadership"),
        ("self_assessment", "Self-Assessment"),
        ("cla_fla_concept", "CLA & FLA Concept"),
    ]
    
    group = models.ForeignKey(SelfHelpGroup, on_delete=models.CASCADE, related_name="annualGroupData")
    amount_regular_saving = models.DecimalField(max_digits=10, decimal_places=2)
    shg_capital = models.DecimalField(max_digits=10, decimal_places=2)
    num_members_taken_loan = models.PositiveIntegerField()
    smallest_loan_given = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    largest_loan_given = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    amount_loans_written_off = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    amount_invested_in_group_iga = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    group_iga_code1 = models.CharField(max_length=50, blank=True, null=True)
    income_social_savings = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    expenditure_social_savings = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    num_shg_members_social_support = models.PositiveIntegerField(default=0)
    num_people_outside_shg_social_support = models.PositiveIntegerField(default=0)
    num_other_supporting_institutions = models.PositiveIntegerField(default=0)
    min_monthly_personal = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    training_received_per_year = models.PositiveIntegerField(default=0) 
    shg_member_health_care_support_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    other_insurance_need_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    other_social_need_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    others = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    training_received_in_year = ArrayField(
        models.CharField(max_length=50, choices=TRAINING_RECEIVED_CHOICES),
        default=list,
        blank=True
    )
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name
