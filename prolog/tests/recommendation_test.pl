/*  SmartPC — Pruebas unitarias PLUnit del motor de recomendacion (Fase 5A)
 *
 *  Todos los datos aqui son fixtures sinteticos aislados exclusivamente para tests.
 *  Ejecucion desde la raiz:
 *    swipl -q -s prolog/tests/recommendation_test.pl -g "run_tests, halt"
 */

:- use_module('../main').
:- use_module('../rules/recommendation').

sample_candidates(data{
    'CPU': [
        data{
            id: 'cpu-igpu', role: 'CPU', quantity: 1, certified: false, price_cents: 80000,
            socket: 'AM5', generacion: 'RYZEN 7000', memory_types: ['DDR5'],
            igpu: true, cooler_included: true, cpu_max_w: 88
        },
        data{
            id: 'cpu-no-igpu', role: 'CPU', quantity: 1, certified: false, price_cents: 50000,
            socket: 'AM4', generacion: 'RYZEN 5000', memory_types: ['DDR4'],
            igpu: false, cooler_included: true, cpu_max_w: 88
        }
    ],
    'PLACA': [
        data{
            id: 'board-am5', role: 'PLACA', quantity: 1, certified: false, price_cents: 60000,
            socket: 'AM5', chipset: 'B650', memory_type: 'DDR5',
            memory_max_gb: 128, memory_slots: 4, m2_slots: 2, sata_ports: 4,
            form_factor: 'MICRO-ATX', board_estimated_w: 50
        },
        data{
            id: 'board-am4', role: 'PLACA', quantity: 1, certified: false, price_cents: 40000,
            socket: 'AM4', chipset: 'B550', memory_type: 'DDR4',
            memory_max_gb: 128, memory_slots: 4, m2_slots: 2, sata_ports: 4,
            form_factor: 'MICRO-ATX', board_estimated_w: 50
        }
    ],
    'RAM': [
        data{
            id: 'ram-ddr5-16', role: 'RAM', quantity: 1, certified: false, price_cents: 30000,
            memory_type: 'DDR5', capacity_gb: 16, modules: 2, component_power_w: 6
        },
        data{
            id: 'ram-ddr4-8', role: 'RAM', quantity: 1, certified: false, price_cents: 15000,
            memory_type: 'DDR4', capacity_gb: 8, modules: 2, component_power_w: 5
        }
    ],
    'ALMACENAMIENTO': [
        data{
            id: 'ssd-1tb', role: 'ALMACENAMIENTO', quantity: 1, certified: false, price_cents: 25000,
            storage_bus: 'M2', component_power_w: 5
        }
    ],
    'GPU': [
        data{
            id: 'gpu-4060', role: 'GPU', quantity: 1, certified: false, price_cents: 140000,
            length_mm: 240, gpu_board_w: 115, gpu_recommended_psu_w: 550
        }
    ],
    'FUENTE': [
        data{
            id: 'psu-650', role: 'FUENTE', quantity: 1, certified: false, price_cents: 25000,
            psu_continuous_w: 650, length_mm: 140, psu_form_factor: 'ATX'
        }
    ],
    'GABINETE': [
        data{
            id: 'case-1', role: 'GABINETE', quantity: 1, certified: false, price_cents: 30000,
            supported_form_factors: ['ATX', 'MICRO-ATX'], gpu_max_length_mm: 350, psu_max_length_mm: 180
        }
    ]
}).

:- begin_tests(smartpc_recommendation).

test(optional_gpu_profile_allows_igpu_build_with_storage_and_exact_budget) :-
    sample_candidates(Cands),
    % Exacto sin GPU: 800 + 600 + 300 + 250 + 250 + 300 = 2500.00 PEN (250000 cents)
    Payload = data{
        budget_cents: 250000,
        max_alternatives: 3,
        max_nodes: 2000,
        soft_time_limit_seconds: 2.0,
        profile: data{
            ram_minima_gb: 16,
            requiere_gpu_dedicada: false,
            prioridad_cpu: 10,
            prioridad_gpu: 5,
            rules: [
                data{role: 'CPU', porcentaje_min_bp: 3500, porcentaje_max_bp: 4500, obligatorio: true, prioridad: 1},
                data{role: 'GPU', porcentaje_min_bp: 1500, porcentaje_max_bp: 2500, obligatorio: false, prioridad: 3}
            ]
        },
        candidates: Cands,
        chipset_matrix: [
            data{socket: 'AM5', generacion: 'RYZEN 7000', chipset: 'B650', requiere_actualizacion: false}
        ]
    },
    recommend_configurations(Payload, Res),
    Res.search_truncated == false,
    Res.stop_reason == 'EXHAUSTED',
    Res.proposals = [P1],
    P1.total_cents == 250000,
    P1.unused_budget_cents == 0,
    % Incluye ALMACENAMIENTO aunque no haya regla de presupuesto para almacenamiento
    once((member(I, P1.items), I.role == 'ALMACENAMIENTO')),
    % No forzo GPU dedicada
    \+ (member(G, P1.items), G.role == 'GPU').

test(one_cent_under_minimum_proves_no_solution_in_domain) :-
    sample_candidates(Cands),
    Payload = data{
        budget_cents: 249999,
        max_alternatives: 3,
        max_nodes: 2000,
        soft_time_limit_seconds: 2.0,
        profile: data{
            ram_minima_gb: 16,
            requiere_gpu_dedicada: false,
            prioridad_cpu: 10,
            prioridad_gpu: 5,
            rules: []
        },
        candidates: Cands,
        chipset_matrix: []
    },
    recommend_configurations(Payload, Res),
    Res.proposals == [],
    Res.search_truncated == false,
    Res.stop_reason == 'EXHAUSTED'.

test(required_gpu_profile_uses_two_8gb_ram_kits_to_satisfy_16gb_min) :-
    sample_candidates(Cands),
    % AM4 + 2 kits de 8GB (300.00) + GPU 1400.00 + resto = 500+400+300+250+1400+250+300 = 3400.00 PEN
    Payload = data{
        budget_cents: 340000,
        max_alternatives: 3,
        max_nodes: 5000,
        soft_time_limit_seconds: 2.0,
        profile: data{
            ram_minima_gb: 16,
            requiere_gpu_dedicada: true,
            prioridad_cpu: 5,
            prioridad_gpu: 7,
            rules: [
                data{role: 'GPU', porcentaje_min_bp: 3500, porcentaje_max_bp: 4500, obligatorio: true, prioridad: 1}
            ]
        },
        candidates: Cands,
        chipset_matrix: [
            data{socket: 'AM4', generacion: 'RYZEN 5000', chipset: 'B550', requiere_actualizacion: false}
        ]
    },
    recommend_configurations(Payload, Res),
    Res.proposals = [P1],
    P1.total_cents == 340000,
    once((member(RamI, P1.items), RamI.role == 'RAM', RamI.quantity == 2)),
    once((member(GpuI, P1.items), GpuI.role == 'GPU', GpuI.product_id == 'gpu-4060')).

test(missing_ram_capacity_cannot_satisfy_ram_minimum) :-
    sample_candidates(Cands0),
    RamNoCap = [
        data{
            id: 'ram-nocap', role: 'RAM', quantity: 1, certified: false, price_cents: 10000,
            memory_type: 'DDR5', capacity_gb: null, modules: 2
        }
    ],
    put_dict('RAM', Cands0, RamNoCap, Cands),
    Payload = data{
        budget_cents: 500000,
        max_alternatives: 3,
        max_nodes: 2000,
        soft_time_limit_seconds: 2.0,
        profile: data{ram_minima_gb: 16, requiere_gpu_dedicada: false, rules: []},
        candidates: Cands,
        chipset_matrix: []
    },
    recommend_configurations(Payload, Res),
    Res.proposals == [],
    Res.stop_reason == 'EXHAUSTED'.

test(max_nodes_truncation_reports_truncated_honestly) :-
    sample_candidates(Cands),
    Payload = data{
        budget_cents: 500000,
        max_alternatives: 3,
        max_nodes: 3,
        soft_time_limit_seconds: 2.0,
        profile: data{ram_minima_gb: 16, requiere_gpu_dedicada: false, rules: []},
        candidates: Cands,
        chipset_matrix: []
    },
    recommend_configurations(Payload, Res),
    Res.search_truncated == true,
    Res.stop_reason == 'MAX_NODES_REACHED',
    Res.nodes_explored == 3.

test(insufficient_catalog_when_storage_pool_is_empty) :-
    sample_candidates(Cands0),
    put_dict('ALMACENAMIENTO', Cands0, [], Cands),
    Payload = data{
        budget_cents: 500000,
        max_alternatives: 3,
        max_nodes: 2000,
        soft_time_limit_seconds: 2.0,
        profile: data{ram_minima_gb: 16, requiere_gpu_dedicada: false, rules: []},
        candidates: Cands,
        chipset_matrix: []
    },
    recommend_configurations(Payload, Res),
    Res.proposals == [],
    Res.stop_reason == 'INSUFFICIENT_CATALOG'.

test(price_alternatives_keep_economical_even_when_allocation_rank_is_worse, [nondet]) :-
    Cheap = rec(rk(0, 900, 900, a), a, a, 100, 0, 900, 900, []),
    Mid = rec(rk(0, 0, 500, b), b, b, 500, 0, 0, 500, []),
    High = rec(rk(0, 1, 100, c), c, c, 900, 0, 1, 100, []),
    smartpc_recommend:record_valid_proposal(Cheap, 1, st(0,0,false,'EXHAUSTED',[]), S1),
    smartpc_recommend:record_valid_proposal(Mid, 1, S1, S2),
    smartpc_recommend:record_valid_proposal(High, 1, S2, st(_,_,_,_,Pool)),
    smartpc_recommend:select_top_proposals(Pool, 3, [Cheap, Mid, High]),
    smartpc_recommend:select_top_proposals(Pool, 2, [Cheap, High]),
    smartpc_recommend:select_top_proposals(Pool, 1, [Mid]).

:- end_tests(smartpc_recommendation).
