"""Public reference data layer.

Everything in this module comes from publicly accessible sources listed in
SOURCE_REGISTER. Technical specifications are deliberately NOT populated:
they could not be verified from an official datasheet during this build and
are therefore marked "Unavailable – not verified".

Product-to-industry *relevance scores* are SIMULATED ASSUMPTIONS (domain
informed), not Tempsens statements. Each mapping row carries its source label.
"""
from __future__ import annotations

import pandas as pd

ACCESS_DATE = "2026-12-01"
SPEC_UNAVAILABLE = "Unavailable – not verified from an official datasheet in this build"

VERTICALS = [
    "Temperature Sensing Solutions",
    "Electrical Heating Solutions",
    "Specialised Cable Solutions",
]

# --------------------------------------------------------------------------------------
# Source register
# --------------------------------------------------------------------------------------
SOURCE_REGISTER = [
    dict(source_id="S01", source_name="Tempsens official website – page index (llms.txt)",
         url="https://www.tempsens.com/llms.txt", source_type="Official website",
         information_extracted="Official product names and product-page URLs",
         verification_status="Primary source"),
    dict(source_id="S02", source_name="Tempsens – About Us",
         url="https://tempsens.com/about-us/", source_type="Official website",
         information_extracted="Company history milestones (est. 1990, JVs, subsidiaries), served in 75+ countries",
         verification_status="Primary source"),
    dict(source_id="S03", source_name="JM Financial – Tempsens Instruments (India) IPO note (summarises RHP)",
         url="https://www.jmfinancialservices.in/market-news-and-insights/1725603", source_type="Broker note summarising offer document",
         information_extracted="FY24–FY26 restated financials, vertical split, Projects/OEM vs MRO, export share, industry revenue mix, product portfolio",
         verification_status="Secondary source – figures attributed to RHP"),
    dict(source_id="S04", source_name="Chittorgarh – Tempsens Instruments (India) IPO details",
         url="https://www.chittorgarh.com/ipo_faqs/tempsens-instruments-india-ipo/2668/", source_type="IPO information portal",
         information_extracted="Product portfolio by vertical; ~10% temperature-sensor market share FY25",
         verification_status="Secondary source – refers to DRHP"),
    dict(source_id="S05", source_name="HDFC Sky – Tempsens files IPO papers",
         url="https://hdfcsky.com/news/tempsens-instruments-files-ipo-papers", source_type="Financial news",
         information_extracted="FY25 revenue from operations ₹378.53 crore",
         verification_status="Secondary source"),
    dict(source_id="S06", source_name="Tempsens – Investors / DRHP page",
         url="https://tempsens.com/investors/drhp/", source_type="Official investor document",
         information_extracted="Primary offer document location (referenced; figures taken via S03)",
         verification_status="Primary source (not parsed in this build)"),
    dict(source_id="S07", source_name="Tempsens – Events & News",
         url="https://tempsens.com/events/", source_type="Official website",
         information_extracted="Exhibition participation (e.g. Sensor Shenzhen 2026); Apr 2026 acquisition of Techin Gauges",
         verification_status="Primary source"),
    dict(source_id="S08", source_name="Groww – Tempsens Instruments IPO",
         url="https://groww.in/ipo/tempsens-instruments-india-ipo", source_type="IPO information portal",
         information_extracted="Temperature-sensing portfolio incl. transmitters, thermowells, fibre-optic sensors",
         verification_status="Secondary source"),
    dict(source_id="S09", source_name="Flattrade – Tempsens Instruments (India) IPO",
         url="https://flattrade.in/kosh/tempsens-instruments-india-ipo/", source_type="IPO information portal",
         information_extracted="Heater types (immersion, process, skid, cartridge, band, tubular, flexible); cable types",
         verification_status="Secondary source"),
    dict(source_id="S10", source_name="Tempsens – General Catalogue (PDF)",
         url="https://tempsens.com/wp-content/uploads/2025/10/General-Catalogue.pdf", source_type="Official catalogue",
         information_extracted="Three verticals; customer-tailored solutions",
         verification_status="Primary source (summary only)"),
    dict(source_id="S11", source_name="The Machine Maker – interview with Tempsens leadership",
         url="https://themachinemaker.com/?p=48493", source_type="Trade media",
         information_extracted="Heating portfolio incl. laboratory / industrial ovens and furnaces",
         verification_status="Secondary source"),
]

# --------------------------------------------------------------------------------------
# Product master
# --------------------------------------------------------------------------------------
_V_TS, _V_EH, _V_SC = VERTICALS
_OFFICIAL = "Verified – official product page"
_CATEGORY = "Verified – product type named in public offer-document summary"
_INFERRED = "Partially verified – official page exists; category inferred from product name"

# (id, name, vertical, category, subcategory, description, applications, url, source, status)
_PRODUCTS = [
    ("TS-001", "T-101 Thermocouple with Head", _V_TS, "Thermocouples", "Thermocouple assemblies",
     "Thermocouple assembly with connection head, listed on the official product catalogue.",
     "Process temperature measurement", "https://tempsens.com/product/t-101-thermocouple-with-head/", "S01", _OFFICIAL),
    ("TS-002", "Thermocouple Probes", _V_TS, "Thermocouples", "Probes",
     "Thermocouple probe range listed on the official website.",
     "General process and equipment temperature measurement", "https://tempsens.com/product/thermocouple-probes/", "S01", _OFFICIAL),
    ("TS-003", "Thermocouple for Flue Gas Temperature Measurement", _V_TS, "Thermocouples", "Application-specific thermocouples",
     "Application-specific thermocouple for flue-gas temperature measurement (per product title).",
     "Flue gas / stack temperature", "https://tempsens.com/product/thermocouple-for-flue-gas-temperature-measurement/", "S01", _OFFICIAL),
    ("TS-004", "Thermocouple for Pellet Plant", _V_TS, "Thermocouples", "Application-specific thermocouples",
     "Application-specific thermocouple for pellet plants (per product title).",
     "Pellet plant temperature monitoring", "https://tempsens.com/product/thermocouple-for-pellet-plant/", "S01", _OFFICIAL),
    ("TS-005", "Slot RTD", _V_TS, "RTDs", "Slot RTDs",
     "Slot-type resistance temperature detector listed on the official website.",
     "Winding / slot temperature measurement", "https://tempsens.com/product/slot-rtd/", "S01", _OFFICIAL),
    ("TS-006", "Resistance Temperature Detectors (RTD range)", _V_TS, "RTDs", "General RTDs",
     "RTDs are part of the publicly described temperature-sensing portfolio.",
     "Process temperature measurement", "", "S03", _CATEGORY),
    ("TS-007", "ALUGUARD Molten Thermowell", _V_TS, "Thermowells", "Molten-metal thermowells",
     "Thermowell for molten-metal applications (per product title).",
     "Molten aluminium / metal temperature", "https://tempsens.com/product/aluguard-molten-thermowell/", "S01", _OFFICIAL),
    ("TS-008", "Infrared Pyrometers (range)", _V_TS, "Infrared Pyrometers", "Non-contact pyrometers",
     "Infrared pyrometers are part of the publicly described non-contact sensing portfolio.",
     "Non-contact temperature measurement", "", "S03", _CATEGORY),
    ("TS-009", "ThermCAM-384G High Resolution LWIR Ultra Compact Infrared Camera", _V_TS, "Thermal Imaging", "Online thermal imagers",
     "Ultra-compact LWIR infrared camera (per product title).",
     "Online thermal imaging / monitoring", "https://tempsens.com/product/thermcam-384g/", "S01", _OFFICIAL),
    ("TS-010", "ThermCAM-DUO Dual-Sensor Camera for Thermal & Visual Monitoring", _V_TS, "Thermal Imaging", "Online thermal imagers",
     "Dual-sensor camera for thermal and visual monitoring (per product title).",
     "Thermal + visual process monitoring",
     "https://tempsens.com/product/thermcam-duo-high-resolution-dual-sensor-camera-for-thermal-visual-monitoring/", "S01", _OFFICIAL),
    ("TS-011", "ThermEye 640 M", _V_TS, "Thermal Imaging", "Thermal imaging (classification inferred)",
     "Product listed on the official website; description not verified in this build.",
     "Not verified", "https://tempsens.com/product/thermeye-640-m/", "S01", _INFERRED),
    ("TS-012", "Furnace Monitoring Camera (range)", _V_TS, "Furnace Cameras", "Furnace monitoring cameras",
     "Furnace monitoring cameras are named in the public portfolio description.",
     "Furnace interior monitoring", "", "S04", _CATEGORY),
    ("TS-013", "Bimetal Thermometer", _V_TS, "Temperature Gauges", "Bimetal thermometers",
     "Bimetal thermometer listed on the official website.",
     "Local temperature indication", "https://tempsens.com/product/bimetal-thermometer/", "S01", _OFFICIAL),
    ("TS-014", "Gas Filled Temperature Gauge", _V_TS, "Temperature Gauges", "Gas-filled gauges",
     "Gas-filled temperature gauge listed on the official website.",
     "Local / remote temperature indication", "https://tempsens.com/product/gas-filled-temperature-gauge/", "S01", _OFFICIAL),
    ("TS-015", "Autocal CALsys -40/50 High Stability Bath", _V_TS, "Calibration Equipment", "Calibration baths",
     "High-stability calibration bath (per product title).",
     "Temperature sensor calibration", "https://tempsens.com/product/autocal-calsys-40-50-high-stability-bath/", "S01", _OFFICIAL),
    ("TS-016", "LBB55H High Temperature Extended Area Black Body", _V_TS, "Calibration Equipment", "Black-body sources",
     "Extended-area black-body source (per product title).",
     "Infrared instrument calibration", "https://tempsens.com/product/lbb55h-high-temperature-extended-area-black-body/", "S01", _OFFICIAL),
    ("TS-017", "High Accuracy Platinum Resistance Thermometer", _V_TS, "Calibration Equipment", "Reference thermometers",
     "Platinum resistance thermometer listed on the official website.",
     "Reference measurement / calibration", "https://tempsens.com/product/high-accuracy-platinum-resistance-thermometer-2/", "S01", _OFFICIAL),
    ("TS-018", "Transformer Winding and Switchgear Hotspot Measurement", _V_TS, "Fibre Optic & Specialty Sensors", "Hotspot measurement",
     "Hotspot measurement solution for transformer windings and switchgear (per product title).",
     "Transformer / switchgear hotspot monitoring",
     "https://tempsens.com/product/transformer-winding-and-switchgear-hotspot-measurement/", "S01", _OFFICIAL),
    ("TS-019", "Heat Flux Sensor (range)", _V_TS, "Fibre Optic & Specialty Sensors", "Heat flux sensors",
     "Heat flux sensors are named in the public portfolio description.",
     "Heat flux measurement", "", "S03", _CATEGORY),
    ("TS-020", "Temperature Transmitters (range)", _V_TS, "Temperature Transmitters", "Transmitters",
     "Temperature transmitters are named in the public portfolio description.",
     "Signal conditioning / transmission", "", "S08", _CATEGORY),
    # Electrical heating
    ("EH-001", "Immersion Heaters", _V_EH, "Immersion & Process Heaters", "Immersion heaters",
     "Immersion heaters are named in the public portfolio description.", "Liquid heating", "", "S03", _CATEGORY),
    ("EH-002", "Process Heaters", _V_EH, "Immersion & Process Heaters", "Process heaters",
     "Process heaters are named in the public portfolio description.", "Process fluid / gas heating", "", "S03", _CATEGORY),
    ("EH-003", "Skid-Mounted Heaters", _V_EH, "Immersion & Process Heaters", "Skid heaters",
     "Skid heaters are named in the public portfolio description.", "Packaged process heating", "", "S09", _CATEGORY),
    ("EH-004", "Cartridge Heaters", _V_EH, "Component Heaters", "Cartridge heaters",
     "Cartridge heaters are named in the public portfolio description.", "Die / mould / component heating", "", "S03", _CATEGORY),
    ("EH-005", "Band Heaters", _V_EH, "Component Heaters", "Band heaters",
     "Band heaters are named in the public portfolio description.", "Barrel / nozzle heating", "", "S03", _CATEGORY),
    ("EH-006", "Coil Heaters", _V_EH, "Component Heaters", "Coil heaters",
     "Coil heaters are named in the public portfolio description.", "Hot-runner / nozzle heating", "", "S03", _CATEGORY),
    ("EH-007", "Tubular & Flexible Heaters", _V_EH, "Component Heaters", "Tubular / flexible heaters",
     "Tubular and flexible heaters are named in the public portfolio description.", "Surface / air / component heating", "", "S09", _CATEGORY),
    ("EH-008", "Furnace Heaters", _V_EH, "Furnaces & Ovens", "Furnace heaters",
     "Furnace heaters are named in the public portfolio description.", "Furnace heating elements", "", "S03", _CATEGORY),
    ("EH-009", "Laboratory Electrical Furnaces", _V_EH, "Furnaces & Ovens", "Laboratory furnaces",
     "Laboratory electrical furnaces are named in the public portfolio description.", "Laboratory heat treatment / testing", "", "S03", _CATEGORY),
    ("EH-010", "Process Electrical Furnaces", _V_EH, "Furnaces & Ovens", "Industrial furnaces",
     "Process electrical furnaces are named in the public portfolio description.", "Industrial heat treatment", "", "S03", _CATEGORY),
    ("EH-011", "Laboratory / Industrial Ovens", _V_EH, "Furnaces & Ovens", "Ovens",
     "Laboratory and industrial ovens are mentioned in a public leadership interview.", "Drying / curing", "", "S11", _CATEGORY),
    ("EH-012", "Mineral Insulated High Temperature Heating Cable", _V_EH, "Heating Cables & Mats", "MI heating cables",
     "Mineral-insulated high-temperature heating cable (per product title).", "Heat tracing / high-temperature heating",
     "https://tempsens.com/product/mineral-insulated-high-temperature-heating-cable/", "S01", _OFFICIAL),
    ("EH-013", "Floor Heating Mats", _V_EH, "Heating Cables & Mats", "Floor heating mats",
     "Floor heating mats are named in the public portfolio description.", "Floor / space heating", "", "S03", _CATEGORY),
    # Specialised cables
    ("SC-001", "Thermocouple Cable (T-601)", _V_SC, "Thermocouple & Extension Cables", "Thermocouple cables",
     "Thermocouple cable listed on the official website.", "Thermocouple signal extension",
     "https://tempsens.com/product/thermocouple-cable-t-601/", "S01", _OFFICIAL),
    ("SC-002", "FP-101 Thermocouple Cable", _V_SC, "Thermocouple & Extension Cables", "Thermocouple cables",
     "Thermocouple cable listed on the official website.", "Thermocouple signal extension",
     "https://tempsens.com/product/fp-101-thermocouple-cable/", "S01", _OFFICIAL),
    ("SC-003", "Lance Cable", _V_SC, "Special Application Cables", "Lance cables",
     "Lance cable listed on the official website; application details not verified in this build.", "Not verified",
     "https://tempsens.com/product/lance-cable/", "S01", _OFFICIAL),
    ("SC-004", "Instrumentation Cables", _V_SC, "Instrumentation & Control Cables", "Instrumentation cables",
     "Instrumentation cables are named in the public portfolio description.", "Instrument signal wiring", "", "S03", _CATEGORY),
    ("SC-005", "LV Control Cables", _V_SC, "Instrumentation & Control Cables", "Control cables",
     "Low-voltage control cables are named in the public portfolio description.", "Control wiring", "", "S03", _CATEGORY),
    ("SC-006", "LV Power Cables", _V_SC, "Instrumentation & Control Cables", "Power cables",
     "Low-voltage power cables are named in the public portfolio description.", "Power distribution", "", "S03", _CATEGORY),
    ("SC-007", "Mineral Insulated Metal Sheathed Cable", _V_SC, "Mineral Insulated Cables", "MI cables",
     "Mineral-insulated metal-sheathed cable is named in the public portfolio description.", "High-temperature / harsh-environment wiring", "", "S03", _CATEGORY),
    ("SC-008", "Heat Trace Cables", _V_SC, "Heat Trace Cables", "Heat trace cables",
     "Heat trace cables are named in the public portfolio description.", "Pipe / vessel heat tracing", "", "S03", _CATEGORY),
    ("SC-009", "Nickel Alloy Conductors", _V_SC, "Nickel Alloy Conductors", "Nickel alloy conductors",
     "Nickel alloy conductors are named in the public portfolio description.", "Thermocouple / heating conductors", "", "S03", _CATEGORY),
]

# --------------------------------------------------------------------------------------
# Industry master
# --------------------------------------------------------------------------------------
_IND_PUBLIC = "Industry named in public offer-document summary (S03)"
_IND_MODEL = "Business-model segment named in public summary (S03)"
_IND_ASSUMED = "Simulated market-opportunity assumption"

INDUSTRIES = [
    ("IND01", "Steel and Metals", "Primary and secondary metal production, rolling and heat treatment.",
     "High-temperature furnace, ladle and molten-metal measurement", "Thermocouples; Thermowells; Infrared Pyrometers; Furnace Cameras; MI Cables",
     "Blast furnaces, reheating furnaces, molten metal", _IND_PUBLIC),
    ("IND02", "Glass Manufacturing", "Float, container and specialty glass production.",
     "Furnace crown/regenerator and forming temperatures", "Thermocouples; Infrared Pyrometers; Thermal Imaging; Furnace Cameras",
     "Melting furnaces, forming, annealing lehrs", _IND_PUBLIC),
    ("IND03", "Cement", "Clinker and cement production.", "Kiln shell, burning zone and preheater monitoring",
     "Infrared Pyrometers; Thermal Imaging; Thermocouples", "Rotary kilns, preheaters, coolers", _IND_PUBLIC),
    ("IND04", "Oil and Gas", "Upstream / midstream oil and gas operations.", "Process and hazardous-area temperature measurement",
     "Thermocouples; RTDs; Thermowells; Process Heaters; Heat Trace Cables", "Pipelines, separators, heat tracing", _IND_PUBLIC),
    ("IND05", "Petrochemicals", "Refining and petrochemical processing.", "Reactor, furnace and pipeline temperatures",
     "Thermocouples; Thermowells; Process Heaters; Instrumentation Cables", "Reformers, crackers, reactors", _IND_PUBLIC),
    ("IND06", "Power Generation", "Thermal, hydro and nuclear power generation and T&D.",
     "Boiler, turbine and transformer temperatures", "Thermocouples; RTDs; Fibre Optic Sensors; Cables",
     "Boilers, turbines, transformers", _IND_PUBLIC),
    ("IND07", "Automotive", "Vehicle and component manufacturing.", "Heat treatment, moulding, paint-shop ovens",
     "Component Heaters; Thermocouples; Ovens", "Heat treatment, plastic moulding", _IND_PUBLIC),
    ("IND08", "Pharmaceuticals", "Drug manufacturing and laboratories.", "Validated process and lab temperatures",
     "RTDs; Calibration Equipment; Laboratory Furnaces", "Reactors, autoclaves, stability chambers", _IND_ASSUMED),
    ("IND09", "Aerospace", "Aerospace and space-sector manufacturing and testing.", "Test-cell and heat-treatment temperatures",
     "Thermocouples; Heat Flux Sensors; MI Cables", "Engine test cells, heat treatment", _IND_PUBLIC),
    ("IND10", "Defence", "Defence and nuclear applications.", "Specialised high-reliability measurement",
     "Thermocouples; MI Cables; Specialty Sensors", "Test ranges, nuclear facilities", _IND_PUBLIC),
    ("IND11", "Renewable Energy", "Wind, solar, fuel-cell and battery-storage applications.", "Battery and power-electronics temperatures",
     "RTDs; Fibre Optic Sensors; Heating Cables", "Battery storage, fuel cells", _IND_PUBLIC),
    ("IND12", "Chemical Manufacturing", "Bulk and specialty chemicals.", "Reactor and process-line temperatures",
     "Thermocouples; Thermowells; Immersion Heaters; Heat Trace Cables", "Reactors, storage tanks", _IND_PUBLIC),
    ("IND13", "General Industrial Manufacturing", "Diversified manufacturing and plastics.", "Equipment and process temperatures",
     "Component Heaters; Thermocouples; Gauges", "Machines, moulding, process lines", _IND_PUBLIC),
    ("IND14", "Engineering and EPC", "EPC contractors executing industrial projects.", "Project-specified instrumentation packages",
     "Thermocouples; Thermowells; Instrumentation Cables; Process Heaters", "Greenfield / brownfield projects", _IND_MODEL),
    ("IND15", "OEM Manufacturing", "Equipment builders embedding sensors / heaters.", "Embedded sensing and heating",
     "Component Heaters; Thermocouples; RTDs; Cables", "Furnace, kiln and machine builders", _IND_MODEL),
]

# Category x industry relevance (0–1). SIMULATED, domain-informed assumptions.
_REL = {
    "Thermocouples":               dict(IND01=1.0, IND02=.9, IND03=.7, IND04=.7, IND05=.9, IND06=.8, IND07=.5, IND08=.3, IND09=.6, IND10=.6, IND11=.3, IND12=.7, IND13=.5, IND14=.8, IND15=.8),
    "RTDs":                        dict(IND01=.4, IND02=.3, IND03=.3, IND04=.7, IND05=.8, IND06=.9, IND07=.4, IND08=.9, IND09=.4, IND10=.5, IND11=.7, IND12=.8, IND13=.5, IND14=.7, IND15=.7),
    "Thermowells":                 dict(IND01=.8, IND02=.4, IND03=.4, IND04=.9, IND05=.9, IND06=.7, IND07=.2, IND08=.4, IND09=.2, IND10=.3, IND11=.2, IND12=.8, IND13=.3, IND14=.8, IND15=.4),
    "Infrared Pyrometers":         dict(IND01=.9, IND02=.9, IND03=.9, IND04=.3, IND05=.4, IND06=.5, IND07=.4, IND08=.1, IND09=.4, IND10=.3, IND11=.2, IND12=.3, IND13=.4, IND14=.4, IND15=.4),
    "Thermal Imaging":             dict(IND01=.8, IND02=.8, IND03=.9, IND04=.5, IND05=.6, IND06=.7, IND07=.4, IND08=.2, IND09=.4, IND10=.5, IND11=.5, IND12=.4, IND13=.4, IND14=.4, IND15=.3),
    "Furnace Cameras":             dict(IND01=.8, IND02=.9, IND03=.6, IND04=.2, IND05=.6, IND06=.7, IND07=.2, IND08=.0, IND09=.1, IND10=.1, IND11=.1, IND12=.3, IND13=.2, IND14=.3, IND15=.3),
    "Temperature Gauges":          dict(IND01=.4, IND02=.3, IND03=.4, IND04=.7, IND05=.7, IND06=.6, IND07=.3, IND08=.6, IND09=.2, IND10=.3, IND11=.3, IND12=.8, IND13=.6, IND14=.7, IND15=.5),
    "Calibration Equipment":       dict(IND01=.5, IND02=.4, IND03=.3, IND04=.4, IND05=.5, IND06=.6, IND07=.5, IND08=.9, IND09=.7, IND10=.7, IND11=.3, IND12=.5, IND13=.4, IND14=.2, IND15=.5),
    "Fibre Optic & Specialty Sensors": dict(IND01=.3, IND02=.2, IND03=.1, IND04=.3, IND05=.3, IND06=.9, IND07=.2, IND08=.1, IND09=.7, IND10=.7, IND11=.8, IND12=.2, IND13=.2, IND14=.3, IND15=.4),
    "Temperature Transmitters":    dict(IND01=.5, IND02=.4, IND03=.4, IND04=.8, IND05=.8, IND06=.7, IND07=.3, IND08=.6, IND09=.3, IND10=.4, IND11=.4, IND12=.8, IND13=.4, IND14=.8, IND15=.6),
    "Immersion & Process Heaters": dict(IND01=.3, IND02=.2, IND03=.1, IND04=.9, IND05=.9, IND06=.5, IND07=.3, IND08=.6, IND09=.2, IND10=.3, IND11=.4, IND12=.9, IND13=.5, IND14=.8, IND15=.6),
    "Component Heaters":           dict(IND01=.2, IND02=.3, IND03=.1, IND04=.2, IND05=.3, IND06=.2, IND07=.8, IND08=.4, IND09=.3, IND10=.2, IND11=.3, IND12=.3, IND13=.9, IND14=.3, IND15=1.0),
    "Furnaces & Ovens":            dict(IND01=.6, IND02=.5, IND03=.3, IND04=.1, IND05=.2, IND06=.2, IND07=.7, IND08=.6, IND09=.7, IND10=.5, IND11=.4, IND12=.4, IND13=.6, IND14=.3, IND15=.4),
    "Heating Cables & Mats":       dict(IND01=.3, IND02=.2, IND03=.2, IND04=.8, IND05=.8, IND06=.5, IND07=.2, IND08=.3, IND09=.4, IND10=.4, IND11=.5, IND12=.7, IND13=.3, IND14=.7, IND15=.4),
    "Thermocouple & Extension Cables": dict(IND01=.9, IND02=.8, IND03=.7, IND04=.6, IND05=.8, IND06=.8, IND07=.4, IND08=.3, IND09=.5, IND10=.5, IND11=.3, IND12=.6, IND13=.5, IND14=.8, IND15=.8),
    "Instrumentation & Control Cables": dict(IND01=.7, IND02=.5, IND03=.6, IND04=.9, IND05=.9, IND06=.9, IND07=.4, IND08=.5, IND09=.4, IND10=.5, IND11=.7, IND12=.8, IND13=.5, IND14=1.0, IND15=.5),
    "Mineral Insulated Cables":    dict(IND01=.7, IND02=.5, IND03=.3, IND04=.6, IND05=.7, IND06=.8, IND07=.2, IND08=.1, IND09=.8, IND10=.9, IND11=.3, IND12=.4, IND13=.3, IND14=.6, IND15=.6),
    "Special Application Cables":  dict(IND01=.9, IND02=.3, IND03=.2, IND04=.3, IND05=.3, IND06=.3, IND07=.1, IND08=.0, IND09=.2, IND10=.2, IND11=.1, IND12=.2, IND13=.2, IND14=.3, IND15=.3),
    "Heat Trace Cables":           dict(IND01=.2, IND02=.1, IND03=.2, IND04=.9, IND05=.9, IND06=.5, IND07=.1, IND08=.4, IND09=.2, IND10=.3, IND11=.3, IND12=.8, IND13=.2, IND14=.8, IND15=.3),
    "Nickel Alloy Conductors":     dict(IND01=.3, IND02=.2, IND03=.1, IND04=.1, IND05=.2, IND06=.3, IND07=.3, IND08=.1, IND09=.4, IND10=.4, IND11=.3, IND12=.2, IND13=.4, IND14=.2, IND15=.9),
}

# --------------------------------------------------------------------------------------
# Company context (public disclosures, labelled by period and source)
# --------------------------------------------------------------------------------------
COMPANY_CONTEXT = [
    # business_vertical, metric, reporting_period, reported_value, unit, source_id
    ("Company", "Revenue from operations (restated consolidated)", "FY2024", 274.81, "₹ crore", "S03"),
    ("Company", "Revenue from operations (restated consolidated)", "FY2025", 378.53, "₹ crore", "S03"),
    ("Company", "Revenue from operations (restated consolidated)", "FY2026", 444.88, "₹ crore", "S03"),
    ("Company", "Operating profit margin", "FY2026", 22.5, "%", "S03"),
    ("Temperature Sensing Solutions", "Share of revenue from operations", "FY2026", 44.59, "%", "S03"),
    ("Electrical Heating Solutions", "Share of revenue from operations", "FY2026", 20.70, "%", "S03"),
    ("Specialised Cable Solutions", "Share of revenue from operations", "FY2026", 34.71, "%", "S03"),
    ("Company", "Projects / OEM share of revenue", "FY2026", 67.55, "%", "S03"),
    ("Company", "MRO share of revenue", "FY2026", 32.45, "%", "S03"),
    ("Company", "Export share of revenue", "FY2026", 28.52, "%", "S03"),
    ("Company", "Export share of revenue", "FY2025", 26.70, "%", "S03"),
    ("Company", "Revenue from repeat customers", "FY2025", 71.01, "%", "S03"),
    ("Company", "Revenue from repeat customers", "FY2026", 46.35, "%", "S03"),
    ("Company", "Industry mix – Petrochemicals", "FY2026", 21.45, "%", "S03"),
    ("Company", "Industry mix – Metals", "FY2026", 19.68, "%", "S03"),
    ("Company", "Industry mix – Power", "FY2026", 12.27, "%", "S03"),
    ("Company", "Industry mix – Manufacturing", "FY2026", 9.42, "%", "S03"),
    ("Company", "Industry mix – Trading", "FY2026", 9.58, "%", "S03"),
    ("Company", "Industry mix – Defence & nuclear", "FY2026", 6.95, "%", "S03"),
    ("Company", "Industry mix – Glass", "FY2026", 6.74, "%", "S03"),
    ("Company", "Industry mix – Plastic", "FY2026", 3.90, "%", "S03"),
    ("Company", "Industry mix – Others", "FY2026", 9.99, "%", "S03"),
    ("Temperature Sensing Solutions", "Approx. market share – temperature sensors (India)", "FY2025", 10.0, "%", "S04"),
    ("Company", "Year established", "—", 1990, "year", "S02"),
]

DISCLOSED_MODEL = {
    "Company": dict(
        disclosed_business_model="Customised, make-to-order thermal engineering across three verticals; revenue from Projects/OEM and MRO channels",
        disclosed_distribution_model="Direct sales in India and exports; distributor network (detailed split not disclosed in sources used)",
        disclosed_marketing_activity="Participation in industry exhibitions (e.g. Sensor Shenzhen 2026, per Events page S07)",
    )
}


def products_df() -> pd.DataFrame:
    cols = ["product_id", "product_name", "vertical", "category", "subcategory", "product_description",
            "application", "official_product_url", "source_document", "verification_status"]
    df = pd.DataFrame(_PRODUCTS, columns=cols)
    df["technical_specifications"] = SPEC_UNAVAILABLE
    df["is_publicly_verified"] = df["verification_status"].str.startswith(("Verified", "Partially")).astype(int)
    df["official_source"] = df["official_product_url"].where(df["official_product_url"] != "", df["source_document"])
    df["last_verified_date"] = ACCESS_DATE
    inds = {r[0]: r[1] for r in INDUSTRIES}
    df["relevant_industries"] = df["category"].map(
        lambda c: "; ".join(inds[k] for k, v in sorted(_REL[c].items(), key=lambda kv: -kv[1]) if v >= 0.7)
    )
    return df


def industries_df() -> pd.DataFrame:
    df = pd.DataFrame(INDUSTRIES, columns=["industry_id", "industry_name", "description",
                                           "typical_temperature_measurement_requirements",
                                           "relevant_product_categories", "typical_applications", "verification_status"])
    df["supporting_public_source"] = df["verification_status"].map(lambda s: "S03" if "S03" in s else "")
    df["application_mapping"] = df["typical_applications"]
    df["requirements_note"] = "Requirement descriptions are general domain context, not Tempsens statements"
    return df


def mapping_df() -> pd.DataFrame:
    prods = products_df()
    rows = []
    mid = 1
    for _, p in prods.iterrows():
        for ind, score in _REL[p["category"]].items():
            if score <= 0:
                continue
            ind_status = dict((r[0], r[6]) for r in INDUSTRIES)[ind]
            rows.append(dict(
                mapping_id=mid, product_id=p["product_id"], industry_id=ind, application=p["application"],
                relevance_score=float(score),
                mapping_source=("Simulated relevance; industry served by company per public summary" if ind_status != _IND_ASSUMED
                                else "Simulated market-opportunity assumption"),
                confidence_level="Medium" if score >= 0.7 else ("Low" if score < 0.4 else "Medium-Low"),
            ))
            mid += 1
    return pd.DataFrame(rows)


def category_relevance() -> dict:
    return _REL


def sources_df() -> pd.DataFrame:
    df = pd.DataFrame(SOURCE_REGISTER)
    df["date_accessed"] = ACCESS_DATE
    return df


def company_context_df() -> pd.DataFrame:
    df = pd.DataFrame(COMPANY_CONTEXT, columns=["business_vertical", "metric", "reporting_period",
                                                "reported_value", "unit", "source_id"])
    src = {s["source_id"]: s["url"] for s in SOURCE_REGISTER}
    df["source_url"] = df["source_id"].map(src)
    df["source_date"] = ACCESS_DATE
    m = DISCLOSED_MODEL["Company"]
    df["disclosed_business_model"] = m["disclosed_business_model"]
    df["disclosed_distribution_model"] = m["disclosed_distribution_model"]
    df["disclosed_marketing_activity"] = m["disclosed_marketing_activity"]
    return df


def export_public_csvs(target_dir) -> None:
    from pathlib import Path

    t = Path(target_dir)
    t.mkdir(parents=True, exist_ok=True)
    products_df().to_csv(t / "public_product_master.csv", index=False)
    industries_df().to_csv(t / "public_industry_master.csv", index=False)
    mapping_df().to_csv(t / "product_industry_mapping.csv", index=False)
    company_context_df().to_csv(t / "public_company_context.csv", index=False)
    sources_df().to_csv(t / "source_register.csv", index=False)
