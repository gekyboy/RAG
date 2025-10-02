"""
Test visualization API data transformation logic.

Verifies the transformation handles edge cases:
- Empty points array
- Missing "z" coordinate (2D projection)
- Missing "preview" field
- Missing "cluster" field
"""
import sys
import io

# Fix Windows encoding for console output
if sys.platform == "win32":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')


def transform_to_frontend_format(scatter_data, method):
    """
    Transform backend scatter_data to frontend format.

    This mimics the transformation logic in visualization_api.py
    """
    frontend_response = {
        "documents": [
            {
                "id": str(point["id"]),
                "coords": [point["x"], point["y"]] + ([point["z"]] if "z" in point else []),
                "text": point.get("preview", point.get("text", "")),
                "metadata": {k: v for k, v in point.items()
                            if k not in ["id", "x", "y", "z", "preview", "cluster", "text"]},
                "cluster": point.get("cluster", 0)
            }
            for point in scatter_data.get("points", [])
        ],
        "clusters": len(set(p.get("cluster", 0) for p in scatter_data.get("points", []))),
        "method": method
    }

    # Add query_point if exists
    if "query_point" in scatter_data:
        qp = scatter_data["query_point"]
        frontend_response["query_point"] = {
            "id": str(qp.get("id", "query")),
            "coords": [qp["x"], qp["y"]] + ([qp["z"]] if "z" in qp else []),
            "text": qp.get("query_text", qp.get("text", "")),
            "cluster": qp.get("cluster"),
            "metadata": {}
        }

    return frontend_response


def test_empty_points():
    """Test empty points array"""
    scatter_data = {"points": []}
    result = transform_to_frontend_format(scatter_data, "tsne")

    assert result["documents"] == []
    assert result["clusters"] == 0  # Empty set has length 0
    assert result["method"] == "tsne"
    assert "query_point" not in result
    print("✅ Empty points test passed")


def test_2d_projection():
    """Test 2D projection (no z coordinate)"""
    scatter_data = {
        "points": [
            {"id": 0, "x": 1.5, "y": 2.3, "preview": "doc text", "cluster": 0},
            {"id": 1, "x": -0.5, "y": 1.1, "preview": "another doc", "cluster": 1}
        ]
    }
    result = transform_to_frontend_format(scatter_data, "tsne")

    assert len(result["documents"]) == 2
    assert result["documents"][0]["coords"] == [1.5, 2.3]  # No z
    assert result["documents"][1]["coords"] == [-0.5, 1.1]
    assert result["clusters"] == 2  # Two unique clusters
    print("✅ 2D projection test passed")


def test_3d_projection():
    """Test 3D projection (with z coordinate)"""
    scatter_data = {
        "points": [
            {"id": 0, "x": 1.5, "y": 2.3, "z": -0.8, "preview": "doc text", "cluster": 0}
        ]
    }
    result = transform_to_frontend_format(scatter_data, "umap")

    assert result["documents"][0]["coords"] == [1.5, 2.3, -0.8]
    assert result["method"] == "umap"
    print("✅ 3D projection test passed")


def test_missing_preview():
    """Test missing preview field (fallback to text)"""
    scatter_data = {
        "points": [
            {"id": 0, "x": 1.0, "y": 2.0, "text": "fallback text", "cluster": 0},
            {"id": 1, "x": 3.0, "y": 4.0, "cluster": 1}  # No preview or text
        ]
    }
    result = transform_to_frontend_format(scatter_data, "pca")

    assert result["documents"][0]["text"] == "fallback text"
    assert result["documents"][1]["text"] == ""  # Empty string fallback
    print("✅ Missing preview test passed")


def test_missing_cluster():
    """Test missing cluster field (default to 0)"""
    scatter_data = {
        "points": [
            {"id": 0, "x": 1.0, "y": 2.0, "preview": "doc1"},
            {"id": 1, "x": 3.0, "y": 4.0, "preview": "doc2", "cluster": 2}
        ]
    }
    result = transform_to_frontend_format(scatter_data, "tsne")

    assert result["documents"][0]["cluster"] == 0  # Default
    assert result["documents"][1]["cluster"] == 2
    assert result["clusters"] == 2  # {0, 2}
    print("✅ Missing cluster test passed")


def test_query_point_2d():
    """Test query point transformation (2D)"""
    scatter_data = {
        "points": [
            {"id": 0, "x": 1.0, "y": 2.0, "preview": "doc", "cluster": 0}
        ],
        "query_point": {
            "id": "query",
            "x": 1.5,
            "y": 2.5,
            "query_text": "what is this?",
            "cluster": 0
        }
    }
    result = transform_to_frontend_format(scatter_data, "tsne")

    assert "query_point" in result
    assert result["query_point"]["coords"] == [1.5, 2.5]
    assert result["query_point"]["text"] == "what is this?"
    assert result["query_point"]["id"] == "query"
    print("✅ Query point 2D test passed")


def test_query_point_3d():
    """Test query point transformation (3D)"""
    scatter_data = {
        "points": [
            {"id": 0, "x": 1.0, "y": 2.0, "z": 3.0, "preview": "doc", "cluster": 0}
        ],
        "query_point": {
            "x": 1.5,
            "y": 2.5,
            "z": 3.5,
            "query_text": "test query"
        }
    }
    result = transform_to_frontend_format(scatter_data, "umap")

    assert result["query_point"]["coords"] == [1.5, 2.5, 3.5]
    assert result["query_point"]["id"] == "query"  # Default
    print("✅ Query point 3D test passed")


def test_metadata_preservation():
    """Test that extra metadata is preserved"""
    scatter_data = {
        "points": [
            {
                "id": 0,
                "x": 1.0,
                "y": 2.0,
                "preview": "doc",
                "cluster": 0,
                "custom_field": "custom_value",
                "doc_id": "doc123",
                "filename": "test.txt"
            }
        ]
    }
    result = transform_to_frontend_format(scatter_data, "tsne")

    metadata = result["documents"][0]["metadata"]
    assert "custom_field" in metadata
    assert metadata["custom_field"] == "custom_value"
    assert metadata["doc_id"] == "doc123"
    assert metadata["filename"] == "test.txt"

    # These should NOT be in metadata (they're top-level fields)
    assert "id" not in metadata
    assert "x" not in metadata
    assert "y" not in metadata
    assert "preview" not in metadata
    assert "cluster" not in metadata
    print("✅ Metadata preservation test passed")


def test_id_stringification():
    """Test that IDs are converted to strings"""
    scatter_data = {
        "points": [
            {"id": 42, "x": 1.0, "y": 2.0, "preview": "doc", "cluster": 0}
        ],
        "query_point": {
            "id": 99,
            "x": 1.5,
            "y": 2.5,
            "query_text": "query"
        }
    }
    result = transform_to_frontend_format(scatter_data, "tsne")

    assert isinstance(result["documents"][0]["id"], str)
    assert result["documents"][0]["id"] == "42"
    assert isinstance(result["query_point"]["id"], str)
    assert result["query_point"]["id"] == "99"
    print("✅ ID stringification test passed")


if __name__ == "__main__":
    print("\n=== Testing Visualization API Data Transformation ===\n")

    test_empty_points()
    test_2d_projection()
    test_3d_projection()
    test_missing_preview()
    test_missing_cluster()
    test_query_point_2d()
    test_query_point_3d()
    test_metadata_preservation()
    test_id_stringification()

    print("\n✅ All tests passed! Transformation handles all edge cases correctly.\n")
