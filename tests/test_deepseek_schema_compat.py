import unittest

from tools.deepseek_schema_compat import for_deepseek


class DeepSeekSchemaCompatTests(unittest.TestCase):
    def test_nullable_anyof_becomes_type_list(self):
        schema = {"type": "object", "properties": {"x": {"anyOf": [{"type": "string"}, {"type": "null"}]}}}
        result = for_deepseek(schema)
        self.assertNotIn("anyOf", result["properties"]["x"])
        self.assertEqual(result["properties"]["x"]["type"], ["string", "null"])

    def test_object_union_merges_properties(self):
        schema = {"type": "object", "properties": {"x": {"anyOf": [
            {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]},
            {"type": "object", "properties": {"b": {"type": "integer"}}, "required": ["b"]},
        ]}}}
        result = for_deepseek(schema)["properties"]["x"]
        self.assertEqual(result["type"], "object")
        self.assertIn("a", result["properties"])
        self.assertIn("b", result["properties"])

    def test_original_schema_is_not_mutated(self):
        schema = {"anyOf": [{"type": "string"}, {"type": "null"}]}
        for_deepseek(schema)
        self.assertIn("anyOf", schema)


if __name__ == "__main__":
    unittest.main()
