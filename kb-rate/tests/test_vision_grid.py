"""Cell-based mortgage OCR: grid geometry, numeric safety and complete pair proof."""
import sys,unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import vision_grid as g,vision as v,update as u,assist as a
try:
    from PIL import Image,ImageDraw
except ImportError:
    Image=None

class GridTests(unittest.TestCase):
    def setUp(self):
        self.c=u.config()
        self.headers=[(x,90) for x in u.HEADERS]
        self.labels=[(x,90) for x in ['금융채6개월','금융채12개월','금융채5년','신규COFIX6개월','신규COFIX12개월','신잔액COFIX6개월','신잔액COFIX12개월']]
        self.vals=[('3.82','2.50','1.40','4.92','6.32'),('3.80','2.46','1.40','4.86','6.26'),('3.89','2.17','1.40','4.66','6.06'),('3.74','2.63','1.40','4.97','6.37'),('3.74','2.81','1.40','5.15','6.55'),('3.02','3.25','1.40','4.87','6.27'),('3.02','3.21','1.40','4.83','6.23')]
        self.mixed=('3.89','2.18','1.40','4.67','6.07')
    def values(self,xs):return [(x,90) for row in xs for x in row]
    def tables(self):
        return [g.validate_table(self.c,self.headers,self.labels,self.values(self.vals)),
                g.validate_table(self.c,self.headers,[('금융채5년',95)],self.values([self.mixed]))]
    def test_pair_actual_layout_separate_rates(self):
        result=g.assign_pair(self.tables())
        self.assertEqual(set(result),u.SOURCE_KEYS['mort'])
        self.assertEqual(result['m5'],self.mixed)
        self.assertEqual(result['m5v'],self.vals[2])
        date=u.now().date().isoformat()
        canonical=v.canonical(self.c,'mort',{'rows':result,'date':date})
        rec=a.parse_record(self.c,'mort',canonical,self.c['sources']['mort']['url'],'',True)
        self.assertEqual(len(rec['rows']),6)
    def test_five_row_variable(self):
        first,second=self.tables()
        first={k:x for k,x in first.items() if not k.startswith('ignore')}
        self.assertEqual(set(g.assign_pair([first,second])),u.SOURCE_KEYS['mort'])
    def test_incomplete_or_two_variable_rejected(self):
        first,second=self.tables()
        for ts in ([first],[first,first],[second,first],[{k:x for k,x in first.items() if k!='n12'},second]):
            with self.assertRaises(g.GridUnavailable):g.assign_pair(ts)
    def test_wrong_headers_or_labels_rejected(self):
        heads=self.headers.copy();heads[0],heads[1]=heads[1],heads[0]
        with self.assertRaises(g.GridUnavailable):g.validate_table(self.c,heads,self.labels,self.values(self.vals))
        labels=self.labels.copy();labels[4]=('AISC0FIX1272',90)
        with self.assertRaises(g.GridUnavailable):g.validate_table(self.c,self.headers,labels,self.values(self.vals))
    def test_not_guess_decimal_or_allow_extra_digits(self):
        for wrong in ('389','3.890','3.89 2.17','3.8'):
            values=self.values(self.vals);values[0]=(wrong,99)
            with self.assertRaises(g.GridUnavailable):g.validate_table(self.c,self.headers,self.labels,values)
    def test_bad_arithmetic_low_confidence(self):
        for bad in [('8.92',99),('4.92',20)]:
            values=self.values(self.vals);values[3]=bad
            with self.assertRaises(g.GridUnavailable):g.validate_table(self.c,self.headers,self.labels,values)
    def test_explicit_wrong_role_and_wrong_order(self):
        first,second=self.tables()
        second={'m5v':second['bond5']}
        with self.assertRaises(g.GridUnavailable):g.assign_pair([first,second])
        first,second=self.tables()
        with self.assertRaises(g.GridUnavailable):g.assign_pair([dict(reversed(list(first.items()))),second])
    def test_pair_two_pass_and_retry(self):
        first,second=self.tables();grids=[g.Grid(0,600,tuple(range(0,270,30))),g.Grid(0,600,(400,430,460))]
        with patch.object(g,'locate',return_value=grids),patch.object(g,'scan_table',side_effect=[g.GridUnavailable('bad'),first,second,first,second]):
            result=g.recognize_pair(self.c,None,'engine',None,[],lambda *_:'2027-01-01')
        self.assertEqual(result['rows'],g.assign_pair([first,second]));self.assertEqual(result['date'],'2027-01-01')
    def test_pair_conflicting_values_blocks(self):
        first,second=self.tables();other={'bond5':('3.89','2.19','1.40','4.68','6.08')}
        grids=[g.Grid(0,600,tuple(range(0,270,30))),g.Grid(0,600,(400,430,460))]
        with patch.object(g,'locate',return_value=grids),patch.object(g,'scan_table',side_effect=[first,second,first,other]):
            with self.assertRaisesRegex(u.GuardError,'숫자 상충'):g.recognize_pair(self.c,None,'engine',None,[])
    def test_pair_conflicting_dates_blocks(self):
        first,second=self.tables();grids=[g.Grid(0,600,tuple(range(0,270,30))),g.Grid(0,600,(400,430,460))]
        with patch.object(g,'locate',return_value=grids),patch.object(g,'scan_table',side_effect=[first,second,first,second]):
            with self.assertRaisesRegex(u.GuardError,'공시일 상충'):g.recognize_pair(self.c,None,'engine',None,[],lambda _,i:f'2027-01-0{i+1}')
    def test_date_only_label_or_annual_unit(self):
        self.assertEqual(v.grid_date('2027.01.01 (연이율, %)'),'2027-01-01')
        self.assertIsNone(v.grid_date('2027.01.01'))
    def test_grid_pipeline_first_and_legacy_fallback(self):
        im=SimpleNamespace(width=100,height=100,load=lambda:None)
        result={'rows':g.assign_pair(self.tables()),'date':None}
        with patch.object(g,'recognize_pair',return_value=result),patch.object(v,'scan') as scan:
            self.assertEqual(v.recognize(self.c,'mort',im,'engine'),result);scan.assert_not_called()
        with patch.object(g,'recognize_pair',side_effect=g.GridUnavailable('no grid')),patch.object(v,'scan',return_value=[('기준금리 가산금리 우대금리 최저금리 최고금리',98),('신규COFIX6개월 3.74 2.63 1.40 4.97 6.37',98)]):
            self.assertIn('n6',v.recognize(self.c,'mort',im,'engine')['rows'])
    @unittest.skipIf(Image is None,'Pillow only needed for PC geometry tests')
    def test_actual_image_grid_detection_with_sidebar(self):
        im=Image.new('RGB',(1300,900),'white');d=ImageDraw.Draw(im)
        xs=[200,380,510,640,770,900,1030]
        for ys in ([170,200,230,260,290,320,350,380,410],[500,530,560]):
            for y in ys:d.line((xs[0],y,xs[-1],y),fill='#d0d0d0')
            for x in xs:d.line((x,ys[0],x,ys[-1]),fill='#d0d0d0')
        for y in range(170,570,30):d.line((1150,y,1240,y),fill='#a0a0a0')
        found=g.locate(im)
        self.assertEqual([len(k.ys) for k in found],[9,3])
        self.assertTrue(all(len(k.xs)==7 and k.right<1100 for k in found))
    def test_tsv_slots_do_not_shift_missing_number(self):
        tsv='level\tleft\ttop\theight\tconf\ttext\n5\t10\t20\t20\t99\t3.89\n5\t10\t148\t20\t99\t1.40'
        self.assertEqual(g.extract_cells(tsv,64,3),[('3.89',99),('',-1),('1.40',99)])

if __name__=='__main__':unittest.main()
