/*  SmartPC — Pruebas unitarias PLUnit del motor de compatibilidad (Fase 4A)
 *
 *  Todos los datos aqui son fixtures sinteticos aislados exclusivamente para tests.
 *  Ejecucion desde la raiz:
 *    swipl -q -s prolog/tests/compatibility_test.pl -g "run_tests, halt"
 */

:- use_module('../main').
:- use_module('../rules/compatibility').

find_rule(Code, Rules, Rule) :-
    member(Rule, Rules),
    Rule.rule_code == Code,
    !.

:- begin_tests(smartpc_compatibility).

test(empty_configuration_is_por_verificar_and_incomplete) :-
    evaluate_configuration(data{components: [], chipset_matrix: []}, Res),
    Res.overall_status == 'POR_VERIFICAR',
    Res.is_complete == false,
    length(Res.missing_roles, 7),
    Res.rules = [OnlyRule],
    OnlyRule.rule_code == 'CONFIGURATION_EMPTY'.

test(socket_mismatch_produces_incompatible_conflict) :-
    Cpu = data{
        id: 'cpu-1', role: 'CPU', quantity: 1, certified: false,
        socket: 'AM5', generacion: 'RYZEN 7000', igpu: true, cooler_included: true
    },
    Board = data{
        id: 'board-1', role: 'PLACA', quantity: 1, certified: false,
        socket: 'LGA1700', chipset: 'B760'
    },
    evaluate_configuration(data{components: [Cpu, Board], chipset_matrix: []}, Res),
    Res.overall_status == 'INCOMPATIBLE',
    find_rule('CPU_BOARD_SOCKET', Res.rules, SocketRule),
    SocketRule.status == 'INCOMPATIBLE',
    SocketRule.logical_conclusion == 'CONFLICTO',
    SocketRule.evidence_quality == 'COMERCIAL_POR_VERIFICAR'.

test(commercial_match_never_produces_verificada) :-
    Cpu = data{
        id: 'cpu-1', role: 'CPU', quantity: 1, certified: false,
        socket: 'AM5', generacion: 'RYZEN 7000', memory_types: ['DDR5'],
        igpu: true, cooler_included: true
    },
    Board = data{
        id: 'board-1', role: 'PLACA', quantity: 1, certified: false,
        socket: 'AM5', chipset: 'B650', memory_type: 'DDR5',
        memory_max_gb: 128, memory_slots: 4, memory_oc_mts: 7200
    },
    Ram = data{
        id: 'ram-1', role: 'RAM', quantity: 1, certified: false,
        memory_type: 'DDR5', capacity_gb: 32, modules: 2, speed_mts: 6000
    },
    Matrix = [
        data{socket: 'AM5', generacion: 'RYZEN 7000', chipset: 'B650', requiere_actualizacion: false}
    ],
    evaluate_configuration(data{components: [Cpu, Board, Ram], chipset_matrix: Matrix}, Res),
    Res.overall_status == 'POR_VERIFICAR',
    Res.is_complete == false,
    \+ (member(R, Res.rules), R.status == 'VERIFICADA'),
    find_rule('CPU_BOARD_CHIPSET_MATRIX', Res.rules, ChipRule),
    ChipRule.status == 'POR_VERIFICAR',
    ChipRule.evidence_quality == 'MATRIZ_GENERICA_CHIPSET'.

test(chipset_bios_update_produces_condicional_and_preserves_conditions) :-
    Cpu = data{
        id: 'cpu-1', role: 'CPU', quantity: 1, certified: false,
        socket: 'AM4', generacion: 'RYZEN 5000', igpu: false, cooler_included: false
    },
    Board = data{
        id: 'board-1', role: 'PLACA', quantity: 1, certified: false,
        socket: 'AM4', chipset: 'B550'
    },
    Matrix = [
        data{socket: 'AM4', generacion: 'RYZEN 5000', chipset: 'B550', requiere_actualizacion: true}
    ],
    evaluate_configuration(data{components: [Cpu, Board], chipset_matrix: Matrix}, Res),
    % POR_VERIFICAR (por evidencia comercial/BIOS exacta) domina sobre CONDICIONAL
    Res.overall_status == 'POR_VERIFICAR',
    find_rule('CPU_BOARD_CHIPSET_MATRIX', Res.rules, ChipRule),
    ChipRule.status == 'CONDICIONAL',
    ChipRule.conditions \== [],
    % Condiciones de CPU sin iGPU y sin disipador tambien se preservan
    find_rule('VIDEO_OUTPUT', Res.rules, VidRule),
    VidRule.status == 'CONDICIONAL',
    find_rule('CPU_COOLER_INCLUDED', Res.rules, CoolRule),
    CoolRule.status == 'CONDICIONAL',
    length(Res.conditions, CondCount),
    CondCount >= 3.

test(certified_components_can_reach_verificada_when_all_rules_pass) :-
    Cpu = data{
        id: 'cpu-cert', role: 'CPU', quantity: 1, certified: true,
        socket: 'AM5', memory_types: ['DDR5'], igpu: true, cooler_included: true
    },
    Ram = data{
        id: 'ram-cert', role: 'RAM', quantity: 1, certified: true,
        memory_type: 'DDR5'
    },
    evaluate_configuration(data{components: [Cpu, Ram], chipset_matrix: []}, Res),
    Res.overall_status == 'VERIFICADA',
    Res.is_complete == false,
    memberchk('PLACA', Res.missing_roles).

test(precedence_order_incompatible_over_por_verificar_over_condicional_over_verificada) :-
    aggregate_overall_status([
        rule{status: 'VERIFICADA'},
        rule{status: 'CONDICIONAL'}
    ], S1),
    S1 == 'CONDICIONAL',
    aggregate_overall_status([
        rule{status: 'VERIFICADA'},
        rule{status: 'CONDICIONAL'},
        rule{status: 'POR_VERIFICAR'}
    ], S2),
    S2 == 'POR_VERIFICAR',
    aggregate_overall_status([
        rule{status: 'VERIFICADA'},
        rule{status: 'POR_VERIFICAR'},
        rule{status: 'INCOMPATIBLE'}
    ], S3),
    S3 == 'INCOMPATIBLE'.

test(incomplete_power_metrics_never_certify_psu_headroom) :-
    Cpu = data{
        id: 'cpu-1', role: 'CPU', quantity: 1, certified: true,
        cpu_max_w: 120, igpu: true, cooler_included: true
    },
    Board = data{
        id: 'board-1', role: 'PLACA', quantity: 1, certified: true,
        board_estimated_w: null
    },
    Psu = data{
        id: 'psu-1', role: 'FUENTE', quantity: 1, certified: true,
        psu_continuous_w: 850
    },
    evaluate_configuration(data{components: [Cpu, Board, Psu], chipset_matrix: []}, Res),
    find_rule('PSU_POWER_HEADROOM', Res.rules, PsuRule),
    PsuRule.status == 'POR_VERIFICAR',
    memberchk('board.estimated_w', PsuRule.missing_data).

test(case_gpu_length_conflict_preserves_other_conditions) :-
    Cpu = data{
        id: 'cpu-1', role: 'CPU', quantity: 1, certified: false,
        igpu: false, cooler_included: false
    },
    Gpu = data{
        id: 'gpu-1', role: 'GPU', quantity: 1, certified: false,
        length_mm: 390
    },
    Case = data{
        id: 'case-1', role: 'GABINETE', quantity: 1, certified: false,
        gpu_max_length_mm: 350
    },
    evaluate_configuration(data{components: [Cpu, Gpu, Case], chipset_matrix: []}, Res),
    Res.overall_status == 'INCOMPATIBLE',
    find_rule('CASE_GPU_LENGTH', Res.rules, LenRule),
    LenRule.status == 'INCOMPATIBLE',
    Res.conditions \== [].

test(json_entrypoint_roundtrip_and_non_evaluable_rules) :-
    JsonIn = '{"components":[{"id":"psu-1","role":"FUENTE","quantity":1,"certified":false,"psu_form_factor":"ATX","psu_continuous_w":750,"length_mm":140},{"id":"case-1","role":"GABINETE","quantity":1,"certified":false,"psu_max_length_mm":180},{"id":"gpu-1","role":"GPU","quantity":1,"certified":false,"recommended_psu_w":650}],"chipset_matrix":[]}',
    evaluate_configuration_json(JsonIn, 2.0, JsonOut),
    atom_json_dict(JsonOut, Res, [default_tag(data), value_string_as(atom)]),
    Res.overall_status == 'POR_VERIFICAR',
    find_rule('CASE_PSU_FORM_FACTOR', Res.rules, CasePsuRule),
    CasePsuRule.logical_conclusion == 'NO_EVALUABLE',
    find_rule('PSU_GPU_POWER_CONNECTORS', Res.rules, ConnRule),
    ConnRule.logical_conclusion == 'NO_EVALUABLE'.

:- end_tests(smartpc_compatibility).
