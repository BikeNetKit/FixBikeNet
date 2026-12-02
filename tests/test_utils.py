import pandas as pd
import geopandas as gpd
import pytest
import networkx as nx
from networkx.utils.misc import graphs_equal
from shapely.geometry import Point, LineString
from pandas.testing import assert_frame_equal
from pathlib import Path

import fixbikenet as fbn
from fixbikenet import constants, settings
from fixbikenet.utils import (
    _validate_parameters,
    _validate_settings,
    find_edges_to_drop,
    weigh_edges,
    find_contact_nodes,
    find_potential_gaps,
    find_actual_gaps,
    rank_gaps_by_b,
    assign_pbi_to_edges,
    add_point_data_to_net,
    _import_data_files,
    bike_infra_mapping_gdf,
    _get_weighted_distances
)

fbn.constants._ROUTING_PENALTY = {0: 5, 1: 1}
fbn.constants._BETWEENNESS_RANDOM_NODES = 300

def test_validate_parameters():
    with pytest.raises(TypeError):
        _validate_parameters(city_query=7, min_gap_length=500, max_gap_length=1000, export_data=False, import_files={})
    with pytest.raises(TypeError):
        _validate_parameters(city_query='Copenhagen Municipality', min_gap_length='test', max_gap_length=1000, export_data=False, import_files={})
    with pytest.raises(TypeError):
        _validate_parameters(city_query='Copenhagen Municipality', min_gap_length=500, max_gap_length='test',
                             export_data=False, import_files={})
    with pytest.raises(TypeError):
        _validate_parameters(city_query='Copenhagen Municipality', min_gap_length=500, max_gap_length=1000,
                             export_data='test', import_files={})
    with pytest.raises(TypeError):
        _validate_parameters(city_query='Copenhagen Municipality', min_gap_length=500, max_gap_length=1000,
                             export_data=False, import_files=7)
    with pytest.raises(FileNotFoundError):
        _validate_parameters(city_query='Copenhagen Municipality', min_gap_length=500, max_gap_length=1000,
                             export_data=False, import_files={'city_boundary': 'test'})

def test_validate_settings():
    constants._CRS_CALCULATIONS = 7
    with pytest.raises(TypeError):
        _validate_settings()
    constants._CRS_CALCULATIONS = 'auto'
    settings.export_file_format = 'test'
    with pytest.raises(ValueError):
        _validate_settings()
    settings.export_file_format = 'gpkg'
    settings.radius = 'test'
    with pytest.raises(TypeError):
        _validate_settings()
    settings.radius = 2500

@pytest.fixture
def create_test_graph():
    G = nx.MultiDiGraph()
    G.add_edges_from([(1,2), (1,3), (2,3)])
    highway_values = {(1,2,0):{'highway':'cycleway'},
                      (1,3,0):{'highway': 'motorway'},
                      (2,3,0):{'highway':'path'}}
    nx.set_edge_attributes(G,highway_values)
    return G

@pytest.fixture
def create_validation_graph():
    G = nx.MultiDiGraph()
    G.add_edges_from([(1, 2), (1, 3), (2, 3)])
    attributes = {(1,2,0): {'highway': 'cycleway', 'pbi': True},
                  (1,3,0): {'highway': 'motorway', 'pbi': False},
                  (2,3,0): {'highway': 'path', 'pbi': False}}
    nx.set_edge_attributes(G, attributes)
    return G

def test_edge_infra_mapping(create_test_graph, create_validation_graph):
    assert graphs_equal(assign_pbi_to_edges(create_test_graph), create_validation_graph)

@pytest.fixture
def create_parallel_test_graph():
    G = nx.MultiDiGraph()
    G.add_edges_from([(1, 2),(1,2), (1, 3), (2, 3)])
    attributes = {(1, 2, 0): {'highway': 'living_street', 'pbi': True},
                  (1, 2, 1): {'highway': 'living_street', 'pbi': False},
                  (1, 3, 0): {'highway': 'motorway', 'pbi': False},
                  (2, 3, 0): {'highway': 'path', 'pbi': True}}
    nx.set_edge_attributes(G, attributes)
    return G

@pytest.fixture
def create_validation_edge_list():
    edge_list = [(1, 2, 1)]
    return edge_list

def test_find_edges_to_drop(create_parallel_test_graph, create_validation_edge_list):
    assert find_edges_to_drop(create_parallel_test_graph) == create_validation_edge_list

@pytest.fixture
def create_graph_to_weigh():
    G = nx.Graph()
    G.add_edges_from([(1, 2), (1, 3), (2, 3)])
    attributes = {(1, 2): {'length': 10, 'pbi': True},
                  (1, 3): {'length': 4, 'pbi': False},
                  (2, 3): {'length': 5, 'pbi': True}}
    nx.set_edge_attributes(G, attributes)
    return G

@pytest.fixture
def create_weighted_graph():
    G = nx.Graph()
    G.add_edges_from([(1, 2), (1, 3), (2, 3)])
    attributes = {(1, 2): {'length': 10, 'pbi': True, 'weight': 10},
                  (1, 3): {'length': 4, 'pbi': False, 'weight': 20},
                  (2, 3): {'length': 5, 'pbi': True, 'weight': 5}}
    nx.set_edge_attributes(G, attributes)
    return G

def test_weigh_edges(create_graph_to_weigh, create_weighted_graph):
    fbn.constants._ROUTING_PENALTY = {0: 5, 1: 1}
    assert graphs_equal(weigh_edges(create_graph_to_weigh), create_weighted_graph)

@pytest.fixture
def create_validation_contact_nodes():
    contact_nodes = [1,3]
    return contact_nodes

def test_find_contact_nodes(create_weighted_graph, create_validation_contact_nodes):
    assert find_contact_nodes(create_weighted_graph) == create_validation_contact_nodes

@pytest.fixture
def create_test_contact_nodes():
    contact_nodes = [1,3,4]
    return contact_nodes

@pytest.fixture
def create_max_gap_length():
    max_gap_length = 50
    return max_gap_length

@pytest.fixture
def create_test_nodes_gdf():
    nodes ={'osmid':[1,2,3,4],'geometry':[Point(1,1), Point(1000,1000), Point(3,3), Point(2000,2000)]}
    nodes_gdf = gpd.GeoDataFrame(nodes)
    nodes_gdf = nodes_gdf.set_index('osmid')
    return nodes_gdf

@pytest.fixture
def create_validation_gaps():
    gaps = [(1,3)]
    return gaps

def test_find_potential_gaps(create_test_contact_nodes, create_max_gap_length, create_test_nodes_gdf, create_validation_gaps):
    assert find_potential_gaps(create_test_contact_nodes,create_test_nodes_gdf, create_max_gap_length) == create_validation_gaps

@pytest.fixture
def create_graph_for_routing():
    G = nx.Graph()
    G.add_edges_from([(1, 2), (1, 3), (2, 3), (3,4)])
    attributes = {(1, 2): {'length': 10, 'pbi': True, 'weight': 10},
                  (1, 3): {'length': 4, 'pbi': False, 'weight': 20},
                  (2, 3): {'length': 5, 'pbi': True, 'weight': 5},
                  (3, 4): {'length': 6, 'pbi': False, 'weight': 30}}
    nx.set_edge_attributes(G, attributes)
    G_lengths = nx.get_edge_attributes(G, "length")
    nx.set_edge_attributes(G, G_lengths, "distance")
    nx.set_edge_attributes(G, G_lengths, "distance_weighted")
    return G

@pytest.fixture
def create_potential_gaps():
    potential_gaps = [(1,4), (2,3), (3,4)]
    return potential_gaps

@pytest.fixture
def create_validation_found_gap_paths():
    found_gap_paths = ([(1,4), (3,4)], [[1,3,4],[3,4]])
    return found_gap_paths

def test_find_actual_gaps(create_graph_for_routing, create_potential_gaps, create_validation_found_gap_paths):
    assert find_actual_gaps(create_graph_for_routing, create_potential_gaps, 0) == create_validation_found_gap_paths

@pytest.fixture
def create_betweenness_nodes():
    nodes = {'osmid': [1, 2, 3, 4], 'geometry': [Point(1, 1), Point(5000, 5000), Point(3, 3), Point(1000, 1000)]}
    nodes_gdf = gpd.GeoDataFrame(nodes)
    nodes_gdf = nodes_gdf.set_index('osmid')
    return nodes_gdf

@pytest.fixture
def create_radius():
    radius = 2000
    return radius

@pytest.fixture
def create_validation_ebc():
    ebc = {(1,2):154.0, (1,3): 0, (2,3): 154.0, (3,4): 159.0}
    return ebc

# Commented out temporarily
# def test_compute_local_betweenness_centrality(create_graph_for_routing, create_betweenness_nodes, create_radius, create_validation_ebc):
#     assert compute_local_betweenness_centrality(create_graph_for_routing, create_betweenness_nodes, create_radius) == create_validation_ebc

@pytest.fixture
def create_found_paths():
    found_paths = [(1,3,4),(3,4)]
    return found_paths

@pytest.fixture
def create_validation_bs():
    validation_bs = [95.4,159.0]
    return validation_bs

def test_rank_gaps_by_b(create_found_paths, create_graph_for_routing, create_validation_ebc, create_validation_bs):
    assert rank_gaps_by_b(create_found_paths, create_graph_for_routing, create_validation_ebc) == create_validation_bs

@pytest.fixture
def routed_edges_crashes():
    # Nodes of the graph
    A = (800,1800)
    B = (1300,2000)
    C = (1800,1800)
    D = (900,1400)
    E = (1300,1300)
    F = (1800,1200)
    G = (800,800)
    H = (1300,800)

    # Auxiliary nodes
    Z = (1150,1100)

    g = {
        'geometry': [
            LineString([A,B]),
            LineString([A,D]),
            LineString([B,C]),
            LineString([B,E]),
            LineString([C,F]),
            LineString([D,E]),
            LineString([D,G]),
            LineString([E,F]),
            LineString([E,Z,H]),
            LineString([F,H]),
            LineString([G,H])
        ]
    }
    graph = gpd.GeoDataFrame(g, geometry="geometry", crs = "EPSG:3857")
    return graph

@pytest.fixture
def crashes_data():
    # Points from crashes data          In ESPG:3857
    I = Point(0.0089832,0.0080848)      # (1000,900)
    J = Point(0.0125764,0.014373)       # (1400,1600)
    K = Point(0.0080848,0.0134747)      # (900,1500)
    L = Point(0.0071865,0.0116781)      # (800,1300)
    M = Point(0.0062882,0.0134747)      # (700,1500)
    N = Point(0.0098815,0.0134747)      # (1100,1500)
    O = Point(0.0161697,0.0026949)      # (1800,300)
    P = Point(0.014373,0.0116781)       # (1600,1300)
    Q = Point(0.0071865,0.0089832)      # (800,1000)
    R = Point(0.0098815,0.0098815)      # (1100,1100)
    S = Point(0.014373,0.0215596)       # (1600,2400)
    T = Point(0.017068,0.0152714)       # (1900,1700)
    U = Point(0.0107798,0.0062882)      # (1200,700)
    V = Point(0.0089832,0.0161697)      # (1000,1800)
    W = Point(0.0161697,0.0098815)      # (1800,1100)

    c = {
        'geometry': [I,J,K,L,M,N,O,P,Q,R,S,T,U,V,W],
        'num': [1,1,2,3,1,1,1,3,5,1,1,1,1,2,1]
    }
    crashes = gpd.GeoDataFrame(c, geometry="geometry", crs = "EPSG:4326")
    return crashes

@pytest.fixture
def routed_edges_with_crashes_data():
    # Nodes of the graph
    A = (800,1800)
    B = (1300,2000)
    C = (1800,1800)
    D = (900,1400)
    E = (1300,1300)
    F = (1800,1200)
    G = (800,800)
    H = (1300,800)

    # Auxiliary nodes
    Z = (1150,1100)

    g = {
        'num_points': [
            2,  #[A,B]
            3,  #[A,D]
            1,  #[B,C]
            1,  #[B,E]
            1,  #[C,F]
            1,  #[D,E]
            8,  #[D,G]
            3,  #[E,F]
            1,  #[E,Z,H]
            1,  #[F,H]
            2,  #[G,H]
        ],
        'geometry': [
            LineString([A,B]),
            LineString([A,D]),
            LineString([B,C]),
            LineString([B,E]),
            LineString([C,F]),
            LineString([D,E]),
            LineString([D,G]),
            LineString([E,F]),
            LineString([E,Z,H]),
            LineString([F,H]),
            LineString([G,H]),
        ]
    }
    graph = gpd.GeoDataFrame(g, geometry="geometry", crs = "EPSG:3857")
    return graph

def test_add_point_data_to_net_case_success_simple(routed_edges_crashes, crashes_data, routed_edges_with_crashes_data):
    constants._CRS_CALCULATIONS = '3857'
    settings.import_point_data_snap_distance = 500
    assert_frame_equal(
        add_point_data_to_net(crashes_data, routed_edges_crashes),
        routed_edges_with_crashes_data,
        check_dtype=False
    )


@pytest.fixture
def turin_routed_edges_crashes():
    g = gpd.read_file("./tests/test_data/turin_edges_gdf.gpkg")
    return g


@pytest.fixture
def turin_accidents_data():
    c = gpd.read_file("./tests/test_data/turin_crashes.gpkg")
    return c


@pytest.fixture
def turin_routed_edges_with_crashes_data():
    g = gpd.read_file("./tests/test_data/turin_edges_gdf_with_crashes.gpkg")
    return g


def test_add_point_data_to_net_case_success_turin(turin_accidents_data, turin_routed_edges_crashes,
                                                  turin_routed_edges_with_crashes_data):
    constants._CRS_CALCULATIONS = '3857'
    settings.import_point_data_snap_distance = 500
    result = add_point_data_to_net(turin_accidents_data, turin_routed_edges_crashes)

    diff_mask = result['num_points'] != turin_routed_edges_with_crashes_data['num_points']
    if diff_mask.any():
        print("\n\nDifferences found:")
        print(result.loc[diff_mask, ['num_points']])
        print("\nExpected:")
        print(turin_routed_edges_with_crashes_data.loc[diff_mask, ['num_points']])

    assert_frame_equal(
        add_point_data_to_net(turin_accidents_data, turin_routed_edges_crashes),
        turin_routed_edges_with_crashes_data,
        check_dtype=False
    )


def create_import_test_files(test_data_dir):
    test_data_dir.mkdir(parents=True, exist_ok=True)
    point_data_file = test_data_dir / "point_data.gpkg"
    trip_data_file = test_data_dir / "trip_data.csv"

    # Create point data
    point_data = gpd.GeoDataFrame({"id": [1, 2], "name": ["Point A", "Point B"], "geometry": [Point(12.0, 55.0), Point(12.1, 55.1)]},crs="EPSG:4326")
    point_data.to_file(point_data_file, driver="GPKG")

    # Create trip data
    trip_data = pd.DataFrame({"trip_id": [101, 102], "duration": [15, 25], "distance": [1000, 2000]})
    trip_data.to_csv(trip_data_file, index=False)

    return point_data_file, trip_data_file

def test__import_data_files():
    test_data_dir = Path(__file__).parent / "test_data"
    point_data_file, trip_data_file = create_import_test_files(test_data_dir)

    settings.import_path = str(test_data_dir) + "/"

    import_files = {
        "point_data": point_data_file.name,
        "trip_data": trip_data_file.name,
    }

    num_data_files, point_data, trip_data = _import_data_files(import_files)

    assert num_data_files == 2
    assert isinstance(point_data, gpd.GeoDataFrame)
    assert isinstance(trip_data, pd.DataFrame)
    assert len(point_data) == 2
    assert len(trip_data) == 2


@pytest.fixture
def bike_infra_graph():
    g = nx.MultiDiGraph()
    g.add_edge(1, 2, key=0, pbi=1)
    g.add_edge(2, 3, key=0, pbi=0)
    g.add_edge(3, 4, key=1, pbi=1)
    return g


@pytest.fixture
def bike_infra_edges_gdf():
    gdf = gpd.GeoDataFrame({"length": [100, 200, 300], "geometry":[LineString([(0, 0), (1, 0)]), LineString([(1, 0), (2, 0)]), LineString([(2, 0), (3, 0)])]}, index=pd.MultiIndex.from_tuples([(1, 2, 0), (2, 3, 0), (3, 4, 1)], names=["u", "v", "key"]),crs="EPSG:32632")
    return gdf

def test_bike_infra_mapping_gdf(bike_infra_graph, bike_infra_edges_gdf):
    result = bike_infra_mapping_gdf(bike_infra_graph, bike_infra_edges_gdf)

    assert isinstance(result, gpd.GeoDataFrame)
    assert len(result) == 3

    assert result["pbi"].tolist() == [1, 0, 1]

    assert "length" in result.columns
    assert result.geometry.notna().all()
    assert result.crs == bike_infra_edges_gdf.crs
    assert result.index.equals(bike_infra_edges_gdf.index)

@pytest.fixture
def weighted_distances_graph():
    B = nx.MultiGraph()

    B.add_edge(1, 2, key=0, distance=1000, num_types=10)
    B.add_edge(2, 3, key=0, distance=2000, num_types=10)
    B.add_edge(3, 4, key=0, distance=500, num_types=10)
    B.add_edge(4, 4, key=0, distance=0, num_types=5)

    return B


@pytest.mark.parametrize("inverted", [False, True])
def test__get_weighted_distances(weighted_distances_graph, inverted):
    B = weighted_distances_graph

    result = _get_weighted_distances(
        B,
        num_types="num_types",
        inverted=inverted,
    )

    impact = settings.import_data_impact
    max_n = 20 + 1e-10

    expected = {}

    for u, v, k, data in B.edges(keys=True, data=True):
        distance = data["distance"]
        num_types = data["num_types"]

        if distance == 0:
            types_per_km = 0
        else:
            types_per_km = 1000 * num_types / distance

        if inverted:
            expected[(u, v, k)] = distance * (1 + impact * (types_per_km / max_n))
        else:
            expected[(u, v, k)] = distance / (1 + impact * (types_per_km / max_n))

    assert result.keys() == expected.keys()
    for edge in expected:
        assert result[edge] == pytest.approx(expected[edge])
