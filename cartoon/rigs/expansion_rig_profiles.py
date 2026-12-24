"""Measured source-image profiles for the V0.4.5 original school/temple artwork.

Coordinates are pixels of the exact reviewed PNG files (not normalized estimates).
These profiles deliberately exclude grip, seated, pickup and handoff poses.
"""
HUMANS={
 'char_school_boy':dict(file='characters/family/char_school_boy.png',size=(171,466),
   arm=((135,199),(144,242),(153,275)),poly=[(125,192),(141,190),(147,210),(151,236),(156,256),(166,271),(170,285),(165,299),(154,305),(143,296),(142,281),(144,267),(136,249),(131,226),(124,209)],
   left_arm=((37,205),(26,249),(22,280)),left_poly=[(22,196),(50,198),(46,221),(39,245),(37,260),(40,276),(43,291),(37,305),(23,309),(9,304),(3,289),(10,271),(12,255),(16,236),(19,211)],
   mouth=(99,108,22,8),mouth_box=(84,100,115,119),neck=(94,137),eye=((82,77),(122,75)),legs=(84,328,448,18),radius=6),
 'char_school_girl':dict(file='characters/family/char_school_girl.png',size=(173,462),
   arm=((130,188),(140,227),(150,264)),poly=[(118,183),(139,181),(146,209),(151,232),(159,249),(170,270),(170,289),(161,300),(151,303),(143,294),(143,280),(145,265),(137,247),(129,227),(122,204)],
   left_arm=((40,190),(29,231),(23,267)),left_poly=[(28,183),(54,185),(50,207),(44,229),(37,248),(36,262),(41,278),(40,293),(33,308),(19,310),(9,302),(7,287),(12,273),(17,255),(21,232),(24,205)],
   mouth=(103,105,20,7),mouth_box=(87,98,122,115),neck=(99,139),eye=((82,75),(121,71)),legs=(82,351,442,12),radius=6),
 'char_shopkeeper':dict(file='characters/villagers_prof/char_shopkeeper.png',size=(220,471),
   arm=((184,208),(195,250),(202,287)),poly=[(174,198),(191,196),(196,217),(201,244),(207,268),(218,283),(219,299),(211,310),(199,313),(190,303),(190,289),(193,276),(184,254),(179,234),(173,214)],
   left_arm=((31,214),(31,254),(36,290)),left_poly=[(13,207),(47,207),(47,238),(46,256),(49,276),(55,291),(55,313),(46,321),(30,319),(17,313),(11,299),(12,278),(14,259),(14,233)],
   mouth=(113,84,16,5),mouth_box=(103,82,124,92),neck=(103,117),eye=((100,44),(128,42)),legs=(109,319,452,17),radius=7,keep_moustache=True),
 'char_milkman':dict(file='characters/villagers_prof/char_milkman.png',size=(197,489),
   arm=((166,226),(177,270),(183,302)),poly=[(153,216),(176,216),(181,239),(185,261),(192,282),(196,299),(190,318),(180,326),(169,317),(168,303),(171,290),(162,271),(157,248),(152,230)],
   left_arm=((25,231),(25,274),(31,310)),left_poly=[(11,223),(42,222),(43,250),(42,278),(46,296),(50,315),(46,330),(36,339),(21,336),(9,323),(7,305),(10,287),(10,265),(10,243)],
   mouth=(109,98,17,5),mouth_box=(99,96,121,105),neck=(91,120),eye=((94,66),(124,64)),legs=(84,348,470,12),radius=7,keep_moustache=True),
 'char_teacher_male':dict(file='characters/villagers_prof/char_teacher_male.png',size=(181,491),
   arm=((154,230),(161,270),(169,308)),poly=[(142,222),(165,220),(168,242),(172,267),(177,285),(180,305),(178,321),(170,333),(157,333),(150,322),(151,307),(155,289),(148,269),(144,250),(141,237)],
   left_arm=((36,232),(30,274),(35,311)),left_poly=[(22,223),(51,225),(47,248),(43,270),(45,288),(50,304),(52,319),(46,333),(32,337),(18,328),(10,316),(10,296),(13,277),(14,256),(17,238)],
   mouth=(103,96,15,5),mouth_box=(94,94,114,104),neck=(92,119),eye=((91,65),(120,63)),legs=(82,291,471,18),radius=6,keep_moustache=True),
 'char_pandit_pujari':dict(file='characters/myth_fantasy/char_pandit_pujari.png',size=(208,487),
   arm=((184,242),(187,275),(191,305)),poly=[(177,235),(191,233),(194,252),(199,271),(205,290),(207,309),(201,322),(190,327),(180,320),(180,309),(182,292),(176,275),(175,252)],
   left_arm=((33,202),(29,255),(33,308)),left_poly=[(18,192),(45,192),(45,224),(44,254),(46,281),(51,301),(51,319),(45,333),(31,339),(18,330),(11,317),(12,292),(13,268),(13,241),(16,218)],
   mouth=(109,91,24,8),mouth_box=(92,82,129,100),neck=(99,120),eye=((91,56),(124,55)),legs=(96,347,469,11),radius=6),
}
# Bounded amplitudes: long or partially occluded sleeves have a smaller range.
ARM_SCALE={'char_school_boy':.36,'char_school_girl':.30,'char_shopkeeper':.38,
           'char_milkman':.38,'char_teacher_male':.43,'char_pandit_pujari':.27}

# Small reconstructable garment margin under near arms, based on source
# rows; the far arm is not reused for props until measured separately.
GARMENT={
 'char_school_girl':[(236,40),(260,35),(290,31),(308,33)],
 'char_school_boy':[(242,48),(270,43),(300,41)],
 'char_shopkeeper':[(240,44),(274,44),(313,43)],
 'char_milkman':[(255,39),(294,41),(337,43)],
 'char_teacher_male':[(253,45),(291,42),(331,42)],
 'char_pandit_pujari':[(220,45),(260,46),(302,47),(333,47)],
}
# gait tuple: original dimensions, four painted lower-leg roots/ground rows,
# torso seed, bounded stride. The seated rabbit is kept out of this gait.
WILDLIFE={
 'ani_lion':((428,435),((47,310,413),(147,319,404),(234,314,424),(322,312,410)),(205,250),20),
 'ani_elephant':((485,415),((72,295,393),(145,298,387),(220,297,402),(324,280,394)),(220,238),15),
 'ani_monkey':((399,383),((83,284,359),(175,278,343),(259,274,370),(342,270,352)),(184,201),16),
 'ani_deer':((371,468),((27,321,455),(119,320,446),(204,307,462),(267,303,449)),(174,250),17),
 'ani_fox':((460,403),((127,303,373),(232,298,365),(301,280,385),(369,283,372)),(276,239),18),
}

# Fingerprint the reviewed artwork used to measure the profiles.
HUMAN_SHA256={'char_school_boy': '34ae9e30c996d866d3051384fbbc308a463f96fcb1a0f8be14c567dc93cff0a8', 'char_school_girl': '393d2dd72455f75a6ebcc94be4fe2cd49e0d6d0730a4d1fa87525343cca9661d', 'char_shopkeeper': '6012abaac84ab6a8d15f252d1d20f015aad54d3cfd77db3dc9440fc45875dfde', 'char_milkman': '3a9632b4d995d5bd7b9e0b112915e203164ff356e2627a8daf417eec2653951f', 'char_teacher_male': 'b069bf1dbc12cf62387f34e746c6e05eb6eb39b975b957fe4d400c0b26d63a84', 'char_pandit_pujari': '7660ad7c3b452f6defbb8d06f4cc0eca627ce44f2f2b71310593247e741a43b0'}
WILDLIFE_SHA256={'ani_lion': '9cfd6cd881fbc2b0a64e6a13400dca0b4b24f85e8261ecfcde9dcc964392130b', 'ani_elephant': 'da6e253fe3a37815126b2ab33759105902d587e328f9e468e652e368390d42ae', 'ani_monkey': '0572412df90618c05c2033fe4961bca80e208b933cc5a0f1535318dd87b34631', 'ani_deer': 'e59c8c037fec86caa2dbd1a914001732d5b5ce449a99f131410fecf0be25c986', 'ani_fox': '9cf234bc0281bf6603f4b1468e084e6365a44b1a9c676bee12472e3bf34b782f'}
