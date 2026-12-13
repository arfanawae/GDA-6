# แผนที่ประเทศไทยย่อสเกล (77 จังหวัด) — คู่มือเริ่มต้น

**Engine:** Unreal Engine 5 (ใช้ต่อกับระบบเดิมของโปรเจกต์ เช่น Traffic, HUD, Minimap)
**สเกล:** ระยะทางแนวราบ 1:20 (ระยะจริง 100 กม. = 5 กม. ในเกม), ความสูงภูมิประเทศ 1:10 (เปลี่ยนจาก 1:5 หลังวัดความชันถนนจริง ดูข้อ 11)
**ฉากทดสอบแรก:** กรุงเทพฯ (TH-10), นนทบุรี (TH-12), ปทุมธานี (TH-13) ซึ่งติดกันครบทั้ง 3 จังหวัด

> ส่วนที่เป็น Python (`Tools/GeoPipeline`) ให้ผลลัพธ์เป็น JSON ที่ใช้กับ Engine ไหนก็ได้
> ถ้าจะใช้กับ Unity ให้สลับแกนเป็น Unity X = ตะวันออก, Z = เหนือ และใช้หน่วยเมตร (หาร 100) ส่วนอื่นเหมือนกันทั้งหมด

---

## 1. ตัวเลขที่ควรรู้ก่อนเริ่ม

| รายการ | ของจริง | ในเกม (1:20) |
|---|---|---|
| ประเทศไทยทั้งประเทศ (กรอบ เหนือ-ใต้ × ตะวันออก-ตะวันตก) | ~1,650 × 880 กม. | **82.6 × 44.1 กม.** |
| พื้นที่บก | 513,000 กม.² | ~1,280 กม.² |
| กรุงเทพฯ → เชียงใหม่ (เส้นตรง) | 583 กม. | 29.1 กม. ≈ ขับ **22 นาที** ที่ 100 กม./ชม. |
| กรุงเทพฯ → หาดใหญ่ (เส้นตรง) | 750 กม. | 37.5 กม. ≈ ขับ **28 นาที** |
| ฉากทดสอบ 3 จังหวัด | ~87 × 74 กม. | **4.35 × 3.72 กม.** |
| ถนนสายหลักในฉากทดสอบ (motorway/trunk/primary) | ~3,265 กม. | 163 กม. |

**กฎสำคัญ: ย่อ "ระยะทาง" แต่ไม่ย่อ "วัตถุ"**
รถ คน อาคาร และความกว้างถนนต้องเป็นขนาดจริง (เลนกว้าง 3.5 ม.) ไม่อย่างนั้นจะขับไม่ได้ ผลที่ตามมาคือ:
- ความเร็วรถใช้ค่าจริงได้เลย (100 กม./ชม.) โลกจึงดู "เล็กลง 20 เท่า" ในแง่เวลาเดินทาง
- เมืองที่ถนนหนาแน่นจะเบียดกัน จากการวัดในฉากทดสอบ **ถนนคนละสายที่อยู่ห่างกันไม่ถึง 10 ม. (ในเกม) มีประมาณ 19% ของความยาวถนน** (ดูข้อ 7)
- ความชันถูกขยาย HorizontalScale ÷ VerticalScale เท่า (1:20 ÷ 1:10 = **×2**) ถนนชัน 8% จริงจะชัน 16% ในเกม
- ถนนที่มีเกาะกลาง OSM วาดไว้เป็น 2 เส้นห่างกัน ~20 ม. พอย่อแล้วเหลือ ~1 ม. และทับกัน ตัว Importer แก้ให้อัตโนมัติ (`bSeparateDualCarriageways`)

---

## 2. การแปลงพิกัด (Projection)

ใช้ **Transverse Mercator แบบทรงกลม** โดยให้จุดศูนย์กลางของโลกเกมอยู่ที่ **13.0°N 101.0°E** (กลางประเทศ) เพื่อให้พิกัดในเกมมีค่าไม่เกิน ±42 กม.

```
B        = cos(φ) · sin(λ − λ₀)
Easting  = ½ · R · ln((1 + B) / (1 − B))
Northing = R · (atan2(tan φ, cos(λ − λ₀)) − φ₀)          R = 6,371,008.8 ม.

UE X (เหนือ) = Northing × 100 / HorizontalScale    (cm)
UE Y (ตะวันออก) = Easting × 100 / HorizontalScale   (cm)
UE Z = ความสูง(ม.) × 100 / VerticalScale
```

เหตุผลที่เลือกวิธีนี้:
- เป็น **Conformal** คือรักษารูปทรงและมุม จังหวัดและทางโค้งจึงไม่บิดเบี้ยว (ต่างจากการเอา lat/lon คูณค่าคงที่ตรงๆ ซึ่งยืดแกนตะวันออก-ตะวันตกผิดไป 2–4%)
- ใช้ระบบเดียวครอบคลุมทั้งประเทศ ไม่ต้องแบ่งโซนเหมือน UTM 47/48
- คลาดเคลื่อนจากทรงรี WGS84 ประมาณ 0.3% ซึ่งมองไม่เห็นหลังย่อ 1:20
- สูตรเดียวกันอยู่ทั้งใน Python (`geo_projection.py`) และ C++ (`UDTGeoLibrary`) ข้อมูลที่ import กับพิกัดที่คำนวณตอนเล่นจึงตรงกันเสมอ

ค่าคงที่ทั้งหมดอยู่ 2 ที่ และ **ต้องตรงกัน**: `Tools/GeoPipeline/geo_config.json` กับ `Config/DefaultGame.ini` (`[/Script/Downtown.DTGeoSettings]`)
ถ้าไม่ตรง ตัว Importer จะปฏิเสธไฟล์และบอกค่าที่ต่างกันใน Output Log

> **Large World Coordinates (UE5):** โลกขนาด 83 × 44 กม. ยังอยู่ในขอบเขตที่ double precision ของ UE5 รองรับได้สบาย ไม่ต้องทำ Floating Origin

---

## 3. แหล่งข้อมูล

| ข้อมูล | แหล่ง | License |
|---|---|---|
| ขอบเขต 77 จังหวัด | geoBoundaries `THA ADM1` (gbOpen, มาจาก OSM) | ODbL 1.0 |
| ถนน | HOT/HDX "Thailand Roads (OpenStreetMap Export)" GeoParquet ทั้งประเทศ | ODbL 1.0 |
| ถนน (ทางเลือก) | Geofabrik `thailand-latest.osm.pbf` → `osmium export` เป็น GeoJSON, หรือ Overpass API | ODbL 1.0 |
| แนวชายฝั่ง | OSM land polygons (osmdata.openstreetmap.de) | ODbL 1.0 |
| ความสูง (เฟสถัดไป) | Copernicus DEM GLO-30 / SRTM | ใช้ได้ฟรี ต้องให้เครดิต |

ข้อมูลที่ใช้มาจาก OSM ทั้งหมด จึงต้องใส่เครดิต **"© OpenStreetMap contributors"** ในเกม (ดู `Content/_Downtown/Data/ATTRIBUTION.md`)

---

## 4. Pipeline: จากแผนที่จริงสู่เกม

```
geoBoundaries ADM1 (GeoJSON) ─► build_provinces.py ─► DT_Provinces.json ──► DataTable (FDTProvinceRow)
                                        │                                     └► UDTProvinceSubsystem (เช็กจังหวัด)
                                        ├► map_bounds.json (ขนาดพื้นที่, Minimap bounds)
                                        └► T_Minimap_*.png (แผนที่ระบายสีตามภาค)

HDX roads (GeoParquet) ─► build_roads.py ─► Roads_TestArea.json ─► ADTGeoImporter (ปุ่ม Import ใน Editor)
                                │                                     ├► ADTGeoRoad (ถนน, แบ่งชิ้นตาม World Partition)
                                │                                     ├► ADTTrafficLane (กราฟเลนให้ Traffic AI, ชิดซ้าย)
                                └► จุดที่ถนนข้ามเขตจังหวัด ───────────► └► ADTProvinceSign (ป้าย "ยินดีต้อนรับสู่...")
```

คำสั่งทั้งหมดอยู่ใน `Tools/GeoPipeline/README.md`

### สิ่งที่สคริปต์ทำให้
- **build_provinces.py:** จับคู่รหัส ISO 3166-2 (`TH-10` … `TH-96`) กับตาราง `thai_provinces.csv` (ชื่อไทย, อังกฤษ, ภาคตามระบบ 6 ภาค) → แปลงพิกัด → ลดจำนวนจุด (Simplify 10 ม. ในเกม) → ตัดเกาะที่เล็กกว่า 5 กม.² ทิ้ง → คำนวณจุดอ้างอิง (centroid ที่รับประกันว่าอยู่ในจังหวัด) และรายชื่อจังหวัดที่ติดกัน
- **fetch_capitals.py:** ดึงตำแหน่งตัวเมืองของทั้ง 77 จังหวัดจาก OSM (`capital=4`) มาเก็บใน `thai_province_capitals.csv` แล้ว `build_provinces.py` ใช้เป็น ReferencePoint แทนจุดกึ่งกลางพื้นที่ (ซึ่งบางจังหวัดตกกลางป่า) ทั้ง 77 จุดอยู่ในเขตจังหวัดของตัวเองครบ
- **build_roads.py:** กรองเฉพาะ motorway/trunk/primary (+ ทางเชื่อม) → ตัดให้อยู่ในพื้นที่ทดสอบ → รวมชิ้นถนนที่ OSM แบ่งไว้ → ทางด่วนยกระดับเก็บค่า `level` ไว้ในพิกัด Z ของแต่ละจุด → หาจุดที่ถนนตัดเส้นเขตจังหวัด

### ผลที่ตรวจแล้วกับข้อมูลจริง
- ได้ครบ 77 จังหวัด แบ่งตามภาคได้ เหนือ 9 / อีสาน 20 / กลาง 22 / ตะวันออก 7 / ตะวันตก 5 / ใต้ 14
- พื้นที่กรุงเทพฯ ที่คำนวณได้ 1,576.7 กม.² (ค่าทางการ 1,568.7) รายชื่อจังหวัดที่ติดกรุงเทพฯ ตรงกับความจริงทั้ง 6 จังหวัด
- ฉากทดสอบมีถนน 1,481 ชิ้น และจุดป้ายข้ามเขต 97 จุด (ตัดจุดที่ถนนวิ่งเลียบเส้นเขตออกแล้ว)

---

## 5. โครงสร้างข้อมูลจังหวัด

```cpp
UENUM() enum class EDTThaiRegion { North, Northeast, Central, East, West, South };

USTRUCT() struct FDTProvinceRow : FTableRowBase    // Row Name = "TH-10"
{
    FName      Code;             // "TH-10"
    FText      NameTH;           // "กรุงเทพมหานคร"
    FText      NameEN;           // "Bangkok"
    EDTThaiRegion Region;
    FVector2D  ReferencePoint;   // พิกัดในเกม (cm) ของตัวเมือง (อำเภอเมือง จาก OSM capital=4) ใช้เป็นจุดเกิด/วาร์ป/เช็กพอยต์
    FVector2D  ReferenceLatLon;  // lat/lon ของจุดเดียวกัน
    float      RealAreaKm2;
    TArray<FName> Neighbors;     // จังหวัดที่ติดกัน → เช็กเฉพาะกลุ่มนี้
    TArray<FDTProvinceRing> Rings;  // เส้นขอบเขต (แผ่นดินหลัก + เกาะ)
};
```

นำเข้าโดยลาก `DT_Provinces.json` เข้า Content Browser แล้วเลือก **DataTable** → Row Struct = `DTProvinceRow` จากนั้นตั้งค่าใน `BP_GameMode.ProvinceTable`

---

## 6. ระบบเช็กพอยต์และแจ้งชื่อจังหวัด

ใช้ **Point-in-Polygon บนข้อมูล ไม่ต้องวาง Trigger Volume เอง** (77 จังหวัดวางเองไม่ไหว และเส้นเขตจริงไม่เป็นกล่อง)

`UDTProvinceSubsystem` (World Subsystem):
1. เช็กตำแหน่งผู้เล่นทุก 0.2 วินาที (ถ้าอยู่ในรถจะใช้ตำแหน่งรถ)
2. ลำดับการเช็ก: **จังหวัดปัจจุบัน → จังหวัดที่ติดกัน → ทั้งหมด** โดยกรองด้วย Bounding Box ก่อน ปกติจึงเช็กแค่ 1–7 จังหวัด
3. **Hysteresis:** ต้องอยู่ในจังหวัดใหม่ต่อเนื่อง 0.6 วินาทีก่อนประกาศ จะได้ไม่เด้งรัวๆ ตอนขับเลียบเส้นเขต ส่วนการออกทะเลจะไม่ล้างชื่อจังหวัดเดิม
4. Broadcast `OnProvinceChanged(New, Old, bFirstVisit)` และเก็บรายการจังหวัดที่เคยไป (`GetVisitedCount() / 77`) ใช้ทำความสำเร็จ "เที่ยวครบ 77 จังหวัด" และบันทึกลง Save ได้ด้วย `GetVisited`/`SetVisited`

`UDTHUDWidget::OnProvinceEntered(NameTH, NameEN, Region, bFirstVisit, Visited, Total)` เป็น Event ที่ `WBP_HUD` นำไปแสดง Banner เช่น:

```
┌───────────────────────────────┐
│  ยินดีต้อนรับสู่                │
│  นนทบุรี   NONTHABURI           │
│  ภาคกลาง · จังหวัดใหม่! 2/77     │
└───────────────────────────────┘
```

`ADTProvinceSign`: ป้ายข้างทางที่ Importer วางให้ทุกจุดที่ถนนข้ามเขต วางห่างจากเส้นเขตมา 15 ม. ทางซ้ายของถนน (ไทยขับชิดซ้าย) และหันหน้าเข้าหารถที่วิ่งมา

> **ฟอนต์ภาษาไทย:** ฟอนต์ Roboto ที่ติดมากับ UE ไม่มีตัวอักษรไทย ให้ import **Noto Sans Thai** หรือ **Sarabun** (Google Fonts, OFL) เป็น Font Asset แล้วใช้ใน UMG และ TextRender ไม่อย่างนั้นจะขึ้นเป็นกล่องสี่เหลี่ยม

---

## 7. เรื่องความหนาแน่นของเมือง (ต้องตัดสินใจ)

ถ้าย่อทุกอย่าง 1:20 แบบเท่ากัน กรุงเทพฯ จะเหลือ 2.6 × 3.3 กม. แต่ถนนยังกว้างเท่าเดิม ทางเลือกมีดังนี้:

| ทางเลือก | ข้อดี | ข้อเสีย |
|---|---|---|
| **A. ใช้ OSM เป็นโครงร่าง แล้วออกแบบเมืองเอง** *(แนะนำ)* | ทางหลวงระหว่างจังหวัดตรงตามจริง ส่วนในเมืองจัดวางให้เล่นสนุกได้ | ต้องใช้แรงคนออกแบบเมือง |
| B. นำเข้าเฉพาะ motorway/trunk ในเขตเมือง | อัตโนมัติ ไม่มีถนนทับกัน | ในเมืองถนนน้อยกว่าความจริงมาก |
| C. ย่อไม่เท่ากัน (ในเมือง 1:8, ชนบท 1:25) | เมืองโปร่งขึ้น | ต้องปรับ Projection แบบ piecewise และ lat/lon ในเมืองจะไม่ตรง |

แนะนำเริ่มจาก **A + B** คือนำเข้าทั้งหมดไปดูภาพรวมก่อน แล้วค่อยลบหรือย้ายถนนในเมืองด้วยมือ ส่วนทางหลวงระหว่างเมืองใช้ข้อมูลจริงได้เกือบทั้งหมด

---

## 8. ตั้งค่าฉากทดสอบ 3 จังหวัด (ทีละขั้น)

### 8.1 เตรียมข้อมูล (ทำแล้ว ไฟล์อยู่ใน repo)
- `Content/_Downtown/Data/Provinces/DT_Provinces.json` (ครบ 77 จังหวัด)
- `Content/_Downtown/Data/Roads/Roads_TestArea.json` (TH-10, TH-12, TH-13)
- `Content/_Downtown/Data/Provinces/map_bounds.json`

### 8.2 Project Settings
1. Project Settings → Game → **Downtown Geo**: ตรวจว่า OriginLat 13.0, OriginLon 101.0, HorizontalScale 20 (ตั้งไว้แล้วใน `DefaultGame.ini`)
2. ติดตั้งฟอนต์ภาษาไทย (ข้อ 6)

### 8.3 สร้าง Level
1. File → New Level → **Open World** แล้ว Save เป็น `Content/_Downtown/Maps/L_Test_Bangkok`
2. ลบ Landscape ที่ติดมากับ Template แล้วสร้างใหม่ให้พอดีพื้นที่ทดสอบ (4.35 × 3.72 กม.):
   - Landscape Mode → New, Section Size 127, Sections/Component 2×2, **Number of Components 10 × 10** (2,541 quads), **Scale X/Y = 200** (2 ม./quad) → ได้ **5.08 กม.**
   - Location: **X = 238,090  Y = −465,862  Z = 0** (มุมของ Landscape อยู่ที่มุมพื้นที่ทดสอบ เผื่อขอบไว้ ~350 ม.)
   - กรุงเทพฯ แทบไม่มีความสูง ใช้พื้นราบได้ (แนะนำ) หรือจะใช้ Heightmap จริงก็ได้: `python build_heightmap.py --area test-area --name TestArea --max-quad-m 2.5 --download` แล้ว import ตามค่าที่สคริปต์พิมพ์ออกมา (2017×2017, Scale 246/246/1.0) แต่ข้อมูล Copernicus เป็น DSM จึงมีความสูงอาคารปนมาด้วย (สูงสุดประมาณ 40 ม. หรือ 4 ม. ในเกม)
3. World Settings → World Partition → Runtime Settings → Grid "MainGrid": **Cell Size 25,600** (256 ม.), **Loading Range 76,800** (768 ม.) ซึ่งเหมาะกับรถที่วิ่ง 100–140 กม./ชม.
4. วาง `PlayerStart` ที่ตัวเมืองนนทบุรี: **X = 468,918  Y = −273,270** (Z ให้อยู่เหนือพื้น) แล้วขับลงใต้เข้ากรุงเทพฯ (เขตพระนคร X 418,724  Y −273,606) หรือขึ้นเหนือไปตัวเมืองปทุมธานี (X 567,563  Y −251,346)

### 8.4 นำเข้าถนนและป้าย (ทดสอบทีละโซน)
1. วาง Actor **DTGeoImporter** (Place Actors → ค้นหา "DTGeoImporter")
2. ตั้งค่าใน Details panel:
   - RoadsFile = `_Downtown/Data/Roads/Roads_TestArea.json`
   - **ZoneFilter** = `test-area`, `TH-12`, `Nonthaburi`, `นนทบุรี`, `TH-10,TH-13`, `bangkok-metro`, `north` … หรือเว้นว่าง/`all` เพื่อนำเข้าทั้งไฟล์
   - ProvinceTable = `DT_Provinces` (ค่าเริ่มต้นชี้ไปที่ `/Game/_Downtown/Data/Provinces/DT_Provinces`)
   - SignClass = `BP_ProvinceSign` (ถ้ามีแล้ว)
3. กดปุ่มตามลำดับ:

| ปุ่ม | ทำอะไร |
|---|---|
| **Validate Data** | อ่านไฟล์และตรวจทุกอย่าง แล้วบอกว่า "จะ" spawn อะไรบ้าง แต่ไม่ spawn จริง |
| **Preview Zone** | วาดเส้นขอบจังหวัดในโซนเป็นสีเหลือง และจุดอ้างอิงเป็นทรงกลมสีเขียว ค้างใน Viewport 30 วินาที พร้อม log ขอบเขต (ใช้เช็กว่า Landscape คลุมโซนครบไหม) |
| **Import** | spawn จริง ทุก Actor ติด Tag `DTGeoImported`, `DTGeoRun_<n>`, `DTGeoZone_<โซน>` |
| **Clear Last Run** | ลบเฉพาะของที่ Import รอบล่าสุด |
| **Clear Zone** | ลบของที่ Import ไว้สำหรับโซนใน ZoneFilter |
| **Clear Imported** | ลบของที่ Importer ทุกตัว spawn ไว้ |

- `ClearBeforeImport` (ค่าเริ่มต้น `SameZone`): Import โซนเดิมซ้ำจะลบของเก่าก่อนเสมอ ถ้าเลือก `None` จะวางหลายโซนซ้อนกันได้
- `bTrimRoadsToZone`: ตัดถนนที่เส้นเขตของโซน (ถ้าปิด จะเก็บถนนทั้งเส้นที่แตะโซน)
- World Partition: การ Clear จะเจอเฉพาะ Actor ใน Cell ที่โหลดอยู่ ต้องโหลด Region ก่อน

### 8.5 GameMode / HUD
- `BP_GameMode`: ProvinceTable = `DT_Provinces`, MinimapWorldBounds = ค่า `minimap` ใน `map_bounds.json` (Min 274714, −397901 / Max 709466, −26034)
- `DA_PopulationConfig`: ใส่ `BP_Vehicle_Sedan` (รถ Traffic จะวิ่งบนเลนที่นำเข้ามา)
- `WBP_HUD`: Implement `OnProvinceEntered` เป็น Banner ที่เลื่อนเข้าออกภายใน 3 วินาที
- Minimap: สร้าง `T_Minimap_TestArea.png` ด้วย `build_provinces.py --minimap` แล้ว import เป็น Texture (ใช้ Compression UserInterface2D, ปิด sRGB ได้)

---

## 9. อ่านผลใน Output Log

เปิด **Window → Output Log** แล้วพิมพ์ `LogDTGeo` ในช่อง Search (ทุกบรรทัดของระบบนี้ใช้ Category นี้) ตัวอย่างบรรทัดที่ควรเห็นหลังกด Import:

```
LogDTGeo: [GeoImport] ===== IMPORT run #1 | importer DTGeoImporter_0 | zone 'test-area' =====
LogDTGeo: [GeoImport] Projection: origin 13.0000 N 101.0000 E = world (0,0); horizontal 1:20 (1 km in game = 20 km real, 100 km real = 5.00 km in game); vertical 1:10; road level 700 cm
LogDTGeo: [GeoImport] Province table /Game/_Downtown/Data/Provinces/DT_Provinces.DT_Provinces: 77/77 provinces usable.
LogDTGeo: [GeoImport] Zone 'test-area' -> 3 province(s): TH-10 Bangkok, TH-12 Nonthaburi, TH-13 Pathum Thani
LogDTGeo: [GeoImport] Reading C:/.../Content/_Downtown/Data/Roads/Roads_TestArea.json (334.1 KB)
LogDTGeo: [GeoImport] File projection: origin 13.0000 N 101.0000 E, 1:20
LogDTGeo: [GeoImport] Roads in file 1481 -> spawned ... road pieces, ... traffic lanes (... junction links)
LogDTGeo: [GeoImport]   skipped roads: ... outside zone, 0 malformed, 0 with < 2 valid points; ...
LogDTGeo: [GeoImport] Ground trace: .../... points hit the ground, ... used BaseZ=0
LogDTGeo: [GeoImport] Result bounds X ...  = 4.3x km x 3.7x km in game (8x x 7x km real) | lat 13.5.. , lon 100.3..
LogDTGeo: [GeoImport] ===== done in 1.23 s | undo with 'Clear Last Run' (tag DTGeoRun_1) or 'Clear Zone' (tag DTGeoZone_test-area) =====
```

สัญญาณที่ต้องระวัง:
- `Warning: ... point(s) skipped` / `road #N skipped`: ข้อมูลในไฟล์มีพิกัดว่าง ผิดรูปแบบ หรืออยู่นอกขอบเขต (เกิน ±100 กม.) ระบบข้ามรายการนั้นไป แสดงรายละเอียด 10 รายการแรก (ปรับได้ที่ `MaxDetailedWarnings`)
- `Error: ... projection mismatch`: ไฟล์ถูกสร้างด้วยสเกลหรือ Origin คนละค่ากับ Project Settings ระบบจะไม่ spawn อะไรเลย
- `No ground under ANY point`: ไม่มี Landscape ใต้โซน หรือ Cell ยังไม่โหลด ให้กด Preview Zone เพื่อดูตำแหน่ง
- `Zone provinces NOT in this file`: ไฟล์ถนนไม่ครอบคลุมจังหวัดนั้น ให้สร้างไฟล์ใหม่ด้วย `build_roads.py --area ...`

ตอนเล่น (PIE) ใช้คำสั่ง Console (กด `~`):

| คำสั่ง | ผลใน Log |
|---|---|
| `dt.Province.Zone TH-12` / `dt.Province.Zone all` | จำกัดการตรวจจับเฉพาะโซน |
| `dt.Province.List test-area` | รายชื่อจังหวัด จุดอ้างอิง lat/lon และขนาดในเกม/จริง |
| `dt.Province.Where` | ตำแหน่งผู้เล่น (X/Y/Z, lat/lon) และจังหวัดที่อยู่ |
| `dt.Province.Teleport Nonthaburi` | วาร์ป (รับทั้งรหัสและชื่อไทย/อังกฤษ) |
| `dt.Province.ResetVisited` | ล้างความคืบหน้า X/77 |
| `dt.Province.LogChecks 1` | log ทุกจังหวะที่ตรวจเจอจังหวัดใหม่ (ช่วงรอยืนยัน 0.6 วินาที) |
| `dt.Province.DrawBorders 1` | วาดเส้นเขต (เขียว = ปัจจุบัน, เหลือง = ในโซน, เทา = นอกโซน) |

ตอนเริ่ม PIE จะเห็น `[Province] Loaded 77/77 provinces ... (Central 22, Northeast 20, ...)` และเมื่อข้ามเขตจะเห็น
`[Province] Entered TH-12 Nonthaburi / นนทบุรี (Central) from TH-10 Bangkok | FIRST VISIT | visited 2/77 | at X=... (13.86..N 100.49..E)`

## 10. แผนการทดสอบ (สเกล + การโหลด)

| # | ทดสอบ | วิธี | ผ่านเมื่อ |
|---|---|---|---|
| 1 | ความถูกต้องของพิกัด | `dt.Province.DrawBorders 1` ขับดูเส้นเขต | เส้นเขต (เหลือง/เขียว) ตรงกับป้าย และ Banner ขึ้นภายใน ~1 วินาทีหลังข้ามเส้น |
| 2 | ไม่เด้งรัวที่เส้นเขต | ขับเลียบเส้นเขตกรุงเทพฯ–นนทบุรี | Banner ไม่ขึ้นซ้ำรัวๆ |
| 3 | ความรู้สึกของสเกล | จับเวลาขับจากกรุงเทพฯ ไปปทุมธานี (~1.5 กม. ในเกม) | ใช้เวลา 1–2 นาที ถ้ารู้สึกสั้นไปให้ลองปรับ HorizontalScale เป็น 15 แล้ว rebuild |
| 4 | Streaming | ขับทางด่วนเต็มความเร็ว เปิด `wp.Runtime.ToggleDrawRuntimeHash2D`, `stat streaming`, `stat unit` | ไม่มี log "Slow streaming", ไม่มีกระตุกเกิน 33 ms |
| 5 | วาร์ปข้ามจังหวัด | `dt.Province.Teleport TH-13` | ฉากโหลดเสร็จแล้วรถไม่ตกทะลุพื้น |
| 6 | Traffic | เปิด Population | รถ AI วิ่งชิดซ้าย และเลี้ยวต่อเลนที่ทางแยกได้ |

ถ้า Streaming ไม่ทัน: เพิ่ม Loading Range, เปิด HLOD (World Partition → Build HLODs), ลดจำนวน `ADTGeoRoad` ด้วยการเพิ่ม `MaxRoadPieceCm` หรือรวม Mesh

---

## 11. ฉากทดสอบ 2: ภูเขา (เชียงใหม่ – ลำพูน – ลำปาง)

ฉากนี้ใช้ทดสอบภูมิประเทศจริง ถนนบนเขา และ Landscape ขนาดใหญ่ใน World Partition

### 11.1 ความชันของถนน: เหตุผลที่เปลี่ยน VerticalScale เป็น 1:10
วัดจากถนนสายหลักจริงในพื้นที่รวม 1,653 กม. ด้วย Copernicus DEM (สุ่มทุก 200 ม.):

| สเกลความสูง | ความชันที่ 50% ของถนน | 90% | 99% | สัดส่วนถนนที่ชันกว่า 15% |
|---|---|---|---|---|
| ของจริง | 0.9% | 5.0% | 13.4% | — |
| 1:5 (ค่าเดิม) | 3.5% | 20.0% | **53.7%** | **14.4%** |
| **1:10 (ค่าใหม่)** | 1.8% | 10.0% | 26.9% | **4.9%** |
| 1:15 | 1.2% | 6.7% | 17.9% | 2.0% |
| 1:20 (สัดส่วนจริง) | 0.9% | 5.0% | 13.4% | 0.7% |

ที่ 1:5 ถนนบนเขาชันเกิน 50% ซึ่งรถขึ้นไม่ไหว ส่วนที่ 1:10 ดอยอินทนนท์ยังสูง 257 ม. ในเกม ดูเป็นภูเขาชัดเจน
ถนนช่วงที่ยังชันเกิน 15% (ประมาณ 5%) ให้แก้ด้วยการปรับความชันพื้นตามแนวถนนใน Editor (Landscape Splines หรือเครื่องมือ Flatten)
ถ้าต้องการโลกที่ราบกว่านี้ ให้เปลี่ยน `vertical_scale` ใน `geo_config.json` และ `VerticalScale` ใน `DefaultGame.ini` ให้ตรงกัน แล้วสร้าง Heightmap ใหม่

### 11.2 สร้างข้อมูล (ทำครั้งเดียว)
```powershell
cd Tools\GeoPipeline
pip install rasterio Pillow
python build_roads.py --input raw\roads.parquet --area TH-50,TH-51,TH-52 --name North3
python build_heightmap.py --area TH-50,TH-51,TH-52 --name North3 --download --roads ..\..\Content\_Downtown\Data\Roads\Roads_North3.json
```
- ดาวน์โหลด DEM 16 แผ่น (ประมาณ 700 MB ครั้งแรก) ใช้เวลารวมประมาณ 1 นาที
- ผลลัพธ์อยู่ใน `raw/heightmaps/`: `North3_heightmap.r16`, ไฟล์ค่าตั้งค่า `North3_landscape.json` และภาพตรวจ `North3_preview.png`
- `Roads_North3.json` (ถนน 290 ชิ้น, ป้ายข้ามเขต 36 จุด) อยู่ใน repo แล้ว

ตรวจความถูกต้องแล้ว: อ่านค่าความสูงกลับจากไฟล์ `.r16` ด้วยการแปลงแกนแบบเดียวกับ Unreal ได้ดังนี้

| จุด | สูงจริง | ใน Heightmap |
|---|---|---|
| ยอดดอยอินทนนท์ | 2,565 ม. | 2,569 ม. |
| วัดพระธาตุดอยสุเทพ | 1,056 ม. | 1,051 ม. |
| เมืองเก่าเชียงใหม่ | ~305 ม. | 313 ม. |
| ตัวเมืองลำปาง | ~240 ม. | 238 ม. |
| ตัวเมืองลำพูน | ~295 ม. | 295 ม. |

### 11.3 Import ใน Editor
1. File → New Level → Open World → Save เป็น `Content/_Downtown/Maps/L_Test_North`
2. ลบ Landscape เดิม → Landscape Mode → **New → Import from File** → เลือก `North3_heightmap.r16` แล้วใส่ค่าตามที่สคริปต์พิมพ์:

| ช่อง | ค่า |
|---|---|
| Location | X = 2,307,765  Y = −1,852,321  Z = 12,905.36 |
| Scale | X = 422  Y = 422  Z = 51.74 |
| Section Size / Sections per Component | 63×63 quads / 2×2 |
| Number of Components / Overall Resolution | 32×32 / 4033×4033 (กว้าง 17.02 กม. ในเกม) |

   ค่าเหล่านี้ทำให้ระดับน้ำทะเลอยู่ที่ Z = 0 พอดี จึงใช้ร่วมกับ `UDTGeoLibrary::ElevationToWorldZ` ได้
3. **World Partition** → Convert/สร้าง Landscape Streaming Proxies (ปกติขั้นตอน import ทำให้อัตโนมัติใน Open World map)
4. วาง **DTGeoImporter**: RoadsFile = `_Downtown/Data/Roads/Roads_North3.json`, ZoneFilter = `TH-51` (ลำพูน เล็กสุด เหมาะทดสอบรอบแรก) → **Preview Zone** → **Validate Data** → **Import**
   - ใน Log บรรทัด `Ground trace: N/N points hit the ground` ต้องเท่ากันทั้งสองค่า ถ้าไม่เท่ากัน แปลว่า Cell ของ Landscape ยังไม่โหลด ให้โหลด Region ก่อน
5. PIE → `dt.Province.Teleport Lamphun` → ขับทางหลวงหมายเลข 11 ไปลำปาง แล้วดู `[Province] Entered TH-52 Lampang`

### 11.4 สิ่งที่ต้องทดสอบในฉากนี้
- รถขึ้นทางชันระดับ 99% ได้ไหม (ประมาณ 27% ที่ 1:10) ถ้าไม่ได้ ให้เพิ่ม Torque ใน `BP_Vehicle_Sedan` หรือปรับความชันตามแนวถนน
- Streaming ของ Landscape ขนาด 17 กม. ตอนขับเร็ว (`stat streaming`, `wp.Runtime.ToggleDrawRuntimeHash2D`)
- ระยะมองเห็นภูเขาไกลๆ ต้องสร้าง HLOD ของ Landscape ไม่อย่างนั้นภูเขาที่อยู่นอก Loading Range จะหายไป

## 12. ทางหลวงทั้งประเทศ, ถนนบนเขา, ทะเล, Save และแผนที่ใหญ่

### 12.1 ทางหลวงทั้งประเทศ (motorway + trunk)
ไฟล์อยู่ใน repo แล้ว: `Content/_Downtown/Data/Roads/Roads_Highways_<ภาค>.json`

| ภาค | ชิ้นถนน | ระยะจริง | ในเกม | ป้ายข้ามเขต |
|---|---|---|---|---|
| North | 140 | 1,882 กม. | 94 กม. | 18 |
| Northeast | 620 | 6,515 กม. | 326 กม. | 84 |
| Central | 1,154 | 6,476 กม. | 324 กม. | 140 |
| East | 389 | 2,674 กม. | 134 กม. | 34 |
| West | 162 | 1,479 กม. | 74 กม. | 24 |
| South | 408 | 4,463 กม. | 223 กม. | 38 |

- ทางหลวงบางช่วงใน OSM ถูก tag เป็น `primary` (เช่น บางช่วงในภาคเหนือและจังหวัดเลย) ถ้าเห็นถนนขาด ให้สร้างใหม่ด้วย `--classes motorway,trunk,primary`
- สร้างใหม่ได้ด้วย `python build_roads.py --input raw\roads.parquet --area north --name Highways_North --classes motorway,trunk` (`--area` รับชื่อภาค, `bangkok-metro`, `test-area` หรือ `all` ได้แล้ว)
- ใน Editor: DTGeoImporter → RoadsFile = ไฟล์ของภาคนั้น → ZoneFilter = ภาค หรือจังหวัดที่ต้องการ

### 12.2 ปรับพื้นตามแนวถนน (Road beds)
`build_heightmap.py --roads <ไฟล์ถนน> --flatten-roads` จะทำ 3 อย่าง:
1. ปรับความสูงตามแนวถนนให้เรียบ
2. จำกัดความชันไม่ให้เกิน `--max-grade-pct` (ค่าเริ่มต้น 12% ในเกม)
3. ผสานพื้นถนนเข้ากับภูมิประเทศรอบข้าง (`--road-falloff-m`, ค่าเริ่มต้น 15 ม.)

ทางยกระดับ (level > 0) ไม่ถูกปรับ ผลกับเชียงใหม่–ลำพูน–ลำปาง (ถนน 83 กม. ในเกม):

| | 50% | 90% | 99% | ชันสุด | ถนนชันกว่า 15% |
|---|---|---|---|---|---|
| ก่อน | 1.6% | 9.8% | 26.1% | 46.6% | 4.74% |
| **หลัง (12%)** | 0.9% | 7.6% | 12.5% | 17.3% | **0.05%** |

- ดินที่ถูกตัดลึกสุด 26.8 ม. และถมสูงสุด 9.3 ม. (หน่วยในเกม) โดย 99% ของพื้นถนนเปลี่ยนไม่เกิน 7.2 ม.
- ลองตั้ง 15% แล้วได้ร่องตัดลึกเท่าเดิม (มาจากการทำให้เส้นเรียบ ไม่ใช่จากการจำกัดความชัน) จึงใช้ 12% เป็นค่าเริ่มต้น
- ต้อง import Heightmap ใหม่ก่อน แล้วจึงกด Import ถนน เพราะถนนจะวางตามพื้นที่ปรับแล้ว (ดูได้จาก `Ground trace`)

### 12.3 ทะเลและชายฝั่ง
`build_heightmap.py --area TH-82,TH-83 --name Phuket --download --sea`
- ใช้ขอบเขตจังหวัดเป็นตัวกำหนดว่าตรงไหนเป็นแผ่นดิน ส่วนจุดที่สูงเกิน 1 ม. นอกเขตไทยก็นับเป็นแผ่นดินด้วย ที่เหลือเป็นทะเล
- พื้นทะเลลาดลงจากชายฝั่ง 3% จนลึก 10 ม. (ในเกม) ส่วนแผ่นดินชายฝั่งที่ต่ำถูกยกให้สูงอย่างน้อย +0.3 ม. เพื่อไม่ให้ระดับน้ำที่ Z = 0 ทับ
- ผลกับภูเก็ต–พังงา: 59% ของ Landscape เป็นทะเล, ชายฝั่ง 38 ชิ้น (เกาะปิดรอบ 11 เกาะ ยาว 61 กม. ในเกม) → `Content/_Downtown/Data/Coast/Coast_Phuket.json`
- ใน Editor:
  1. Import Heightmap ตามค่าที่สคริปต์พิมพ์ออกมา
  2. วางน้ำที่ Z = 0 ด้วย **Water Body Ocean** (Water plugin) หรือ Plane ใหญ่ที่ใช้ Material น้ำ
  3. DTGeoImporter → CoastFile = `_Downtown/Data/Coast/Coast_Phuket.json` (RoadsFile เว้นว่างได้) → Import จะได้ `DTGeoCoastline` (Spline สีฟ้า) ไว้ใช้เป็นแนวชายหาด, PCG หรือเส้นฝั่งของ Water Body

### 12.4 Save ความคืบหน้า 77 จังหวัด
- `UDTProgressSubsystem` (Game Instance Subsystem) โหลด slot `Downtown_Progress` ตอนเปิดเกม แล้วคืนค่าจังหวัดที่เคยไปเข้า `UDTProvinceSubsystem` อัตโนมัติ ไม่ต้องตั้งค่าอะไร
- จังหวัดใหม่ถูกบันทึกทันทีแบบ async พร้อมเวลาที่ไปครั้งแรก ส่วนจังหวัดปัจจุบันบันทึกตอนปิดเกม
- Console: `dt.Save.Info`, `dt.Save.Now`, `dt.Save.Reset` (log ขึ้นต้นด้วย `[Progress]` ใน LogDTGeo)

### 12.5 แผนที่ใหญ่ (กด M)
- `UDTWorldMapWidget` วาดขอบเขต 77 จังหวัดเองโดยไม่ต้องใช้ Asset:
  - สีทอง = จังหวัดปัจจุบัน, เขียว = เคยไป, เทา = ยังไม่เคยไป
  - ลูกศรแดงแสดงตำแหน่งผู้เล่น
  - หมุน Mouse Wheel เพื่อซูม, ลากเมาส์ซ้ายเพื่อเลื่อน
  - ชื่อจังหวัดแสดงเมื่อซูมตั้งแต่ ×2 ขึ้นไป (ต้องตั้ง LabelFont เป็นฟอนต์ไทย)
- Blueprint Event `OnHoveredProvinceChanged` ใช้ทำ tooltip และ `GetVisitedCountInRegion` ใช้ทำแผงความคืบหน้าแยกตามภาค
- ตั้งค่าตาม `Docs/EditorSetup.md` ข้อ 11

## 13. Roadmap ไปให้ครบ 77 จังหวัด

1. ~~ฉากทดสอบ 2 (ภูเขา)~~ → Pipeline พร้อมแล้ว ดูข้อ 11 (เหลือ import ใน Editor และขับทดสอบ)
2. **Heightmap ทั้งประเทศ:** แบ่ง Landscape ตามภาค ความละเอียด 4–8 ม./quad (ทั้งประเทศ ~83 × 44 กม.) แล้วใช้ PCG เติมรายละเอียด
3. ~~ชายฝั่งและทะเล~~ → ทำแล้ว ดูข้อ 12.3
4. ~~ทางหลวงทั้งประเทศ~~ → ทำแล้ว ดูข้อ 12.1 (ถ้าต้องการถนนครบกว่านี้ ให้เพิ่ม primary)
5. **เมืองหลักแต่ละภาค:** ออกแบบเองตามทางเลือก A ในข้อ 7
6. ~~Save และแผนที่ใหญ่~~ → ทำแล้ว ดูข้อ 12.4–12.5 (ที่เหลือคือหน้าสมุดสะสมแสตมป์ ซึ่งทำใน Blueprint ได้จาก `GetFirstVisitTime`)
