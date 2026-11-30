"""Pinned data coverage and fail-closed region relationship checks; no network."""
import unittest

from services.regions import DATA_VERSION, get_region, list_regions, validate_region


class RegionCatalogTests(unittest.TestCase):
    def test_coverage_unique_codes_and_municipalities(self):
        catalog = list_regions()
        provinces = catalog['provinces']
        self.assertEqual(len(provinces), 31)
        pairs = [(p['code'], c['code']) for p in provinces for c in p['cities']]
        self.assertEqual(len(pairs), 358)
        self.assertEqual(len({city for _, city in pairs}), len(pairs))
        for province, city in pairs:
            self.assertEqual(len(city), 6)
            self.assertTrue(city.isdigit() and city.startswith(province[:2]))
            self.assertEqual(validate_region({
                'province_code': province, 'city_code': city, 'data_version': DATA_VERSION,
            })['city_code'], city)
        for province in provinces:
            if province['code'] in {'110000', '120000', '310000', '500000'}:
                self.assertEqual(len(province['cities']), 1)
                self.assertEqual(province['name'], province['cities'][0]['name'])
        self.assertEqual(get_region('410000', '419001')['city_name'], '济源市')

    def test_invalid_pair_version_shape_and_type_are_rejected(self):
        valid = {'province_code': '110000', 'city_code': '110100', 'data_version': DATA_VERSION}
        invalid = [None, '北京市', {}, {**valid, 'city_code': '310100'},
                   {**valid, 'city_code': '110101'}, {**valid, 'province_code': 110000},
                   {**valid, 'data_version': 'latest'}, {**valid, 'name': '上海市'}]
        for value in invalid:
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_region(value)

    def test_returned_objects_do_not_mutate_catalog(self):
        catalog = list_regions()
        catalog['provinces'][0]['cities'].clear()
        region = get_region('110000', '110100')
        region['city_name'] = '伪造'
        self.assertEqual(get_region('110000', '110100')['city_name'], '北京市')
        self.assertTrue(list_regions()['provinces'][0]['cities'])


if __name__ == '__main__':
    unittest.main()
