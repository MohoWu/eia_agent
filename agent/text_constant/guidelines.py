import yaml
from collections import OrderedDict
from ..logging_config import get_logger

logger = get_logger(__name__)


class Guideline:
    """
    Guidelines for the environmental impact assessment of construction projects.
    """

    def __init__(self, guidelines_file: str):
        with open(guidelines_file, "r") as f:
            self.guidelines = yaml.safe_load(f)

    @staticmethod
    def _ordered_dict_to_dict(obj):
        """
        Recursively convert OrderedDict and dict-like objects to regular dicts.
        This ensures yaml.dump doesn't serialize them as Python objects.
        """
        if isinstance(obj, OrderedDict):
            return {k: Guideline._ordered_dict_to_dict(v) for k, v in obj.items()}
        elif isinstance(obj, dict):
            return {k: Guideline._ordered_dict_to_dict(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [Guideline._ordered_dict_to_dict(item) for item in obj]
        else:
            return obj

    def get_guideline(self, section: str) -> str:
        """
        Get guidelines for a specific section.

        Args:
            section: Section path like "建设项目基本情况/建设项目名称"

        Returns:
            YAML-formatted string containing the nested dictionary structure
            with the specific section guidelines,
            e.g., {"具体编制要求": {"建设项目基本情况": {"建设项目名称": "..."}}}
        """
        general_guidelines = {
            k: v for k, v in self.guidelines.items() if k != "具体编制要求"
        }
        general_guidelines = OrderedDict(
            [
                ("标题", general_guidelines["标题"]),
                ("适用范围", general_guidelines["适用范围"]),
                ("总体要求", general_guidelines["总体要求"]),
                ("其他要求", general_guidelines["其他要求"]),
            ]
        )

        # Navigate to the specific section in "具体编制要求"
        compiled = self.guidelines.get("具体编制要求", {})
        section_path = section.split("/")

        # Navigate through the nested structure to find the value
        current = compiled
        for key in section_path:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                logger.warning(f"Section path '{section}' not found in guidelines")
                result_dict = OrderedDict(general_guidelines)
                result_dict["具体编制要求"] = {}
                result_dict_regular = self._ordered_dict_to_dict(result_dict)
                return yaml.dump(
                    result_dict_regular,
                    allow_unicode=True,
                    default_flow_style=False,
                    sort_keys=False,
                )

        # Build the nested dictionary structure from the path
        # Start from the leaf value and build up, preserving order
        result = current
        for key in reversed(section_path):
            result = OrderedDict([(key, result)])

        # Wrap in "具体编制要求" - preserve as OrderedDict to maintain nested order
        specific_guidelines = OrderedDict([("具体编制要求", result)])

        # Combine in the desired order: general guidelines first, then specific
        # Use OrderedDict.update() to preserve order
        result_dict = OrderedDict(general_guidelines)
        result_dict.update(specific_guidelines)

        # Convert to YAML string for readable formatting
        # Recursively convert all OrderedDict to regular dict (Python 3.7+ preserves order)
        result_dict_regular = self._ordered_dict_to_dict(result_dict)
        return yaml.dump(
            result_dict_regular,
            allow_unicode=True,
            default_flow_style=False,
            sort_keys=False,
        )

    def get_sections(self) -> list[str]:
        compiled = self.guidelines.get("具体编制要求", {})
        sections = []

        # Traverse the dictionary recursively to collect section paths,
        # ignoring paths where the leaf node is named "备注".
        def traverse(d, path=[]):
            items = []
            for k, v in d.items():
                if isinstance(v, dict):
                    items += traverse(v, path + [k])
                else:
                    # Only add nodes where the last key is not '备注'
                    if k != "备注":
                        items.append("/".join(path + [k]))
            return items

        sections = traverse(compiled)
        return sections
