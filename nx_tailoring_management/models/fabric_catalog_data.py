"""Starter configuration supplied for tailoring fabric catalog; no product combinations."""
BRANDS_MALE = 'Gul Ahmed|J. Junaid Jamshed|Alkaram Studio|Sapphire|Bonanza Satrangi|Khaadi|Diners|Bareeze|Grace Fabrics|Sheikh Gulzar Fabrics|Shabbir Fabrics|Master Fabrics|MTJ|Royal Tag|Edenrobe|Suntex Fabrics'.split('|')
BRANDS_FEMALE = 'Nishat Linen|Sana Safinaz|Maria B|Asim Jofa|Baroque|Cross Stitch|Limelight|Beechtree|Zellbury|So Kamal|Generation|Ethnic|Charizma|Elan|Zara Shahjahan|Kayseria|Saya|Zainab Chottani|Afrozeh|Mushq|Qalamkar|Rang Rasiya'.split('|')
BRANDS_GENERAL = ['Unbranded / Local Fabric', 'Customer Supplied — Unknown Brand', 'Other / Custom Brand']
TYPES_MALE = 'Wash & Wear|Premium Wash & Wear|Winter Wash & Wear|Four Season Wash & Wear|Cotton|Soft Cotton|Hard Cotton|Paper Cotton|Rod Cotton|Latha|Boski|Cotton Satin|Silk Shine|Blended Suiting|Polyester Viscose|Polyester Blend|Wool|Pure Wool|Wool Blend|Khaddar|Karandi|Linen|Dobby|Jacquard|Twill|Gabardine|Corduroy|Denim|Poplin|Herringbone|Velvet'.split('|')
TYPES_FEMALE = 'Lawn|Cotton Lawn|Swiss Lawn|Jacquard Lawn|Slub Lawn|Cambric|Cotton|Cotton Satin|Cotton Silk|Linen|Slub Linen|Viscose|Viscose Lawn|Viscose Slub|Viscose Silk|Karandi|Khaddar|Marina|Marina Twill|Chiffon|Crinkle Chiffon|Georgette|Organza|Net|Cotton Net|Poly Net|Khaddi Net|Jacquard|Dobby|Dobby Jacquard|Raw Silk|Korean Raw Silk|Korean Silk|Grip Silk|Charmeuse Silk|Satin|Crepe|Crepe Silk|Velvet|Tissue|Tissue Silk|Jamawar|Muslin|Voile|Swiss Voile|Pashmina|Tussar Silk|Mesuri|Jamdani|Zari Net|Zari Tissue|Leather Peach'.split('|')
TYPES_GENERAL = ['Other / Custom Fabric Type', 'Unknown Fabric Type']
BRAND_ALIASES = {'Gul Ahmed': 'Ideas\nGul Ahmed / Ideas', 'J. Junaid Jamshed': 'J.\nJunaid Jamshed\nJ. / Junaid Jamshed', 'MTJ': 'Maulana Tariq Jamil'}
TYPE_ALIASES = {'Wash & Wear': 'Wash and Wear\nWash n Wear\nWash N Wear', 'Khaddar': 'Khadi\nKhadhar', 'Cambric': 'Cambrik', 'Jacquard': 'Jacquard Fabric', 'Mesuri': 'Maisuri\nMasuri', 'Tussar Silk': 'Tussah Silk'}


def starter_records(male, female, general, aliases):
    for name in sorted(set(male + female + general)):
        gender = 'both' if name in general or name in male and name in female else 'male' if name in male else 'female'
        yield {'name': name, 'gender_suitability': gender, 'aliases': aliases.get(name, '')}
