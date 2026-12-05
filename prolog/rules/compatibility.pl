/*  SmartPC — Motor Explicable de Compatibilidad en SWI-Prolog (Fase 4A)
 *
 *  Diseno puro y sin estado global (sin predicados dinamicos assertz/retract):
 *  - Toda evaluacion recibe los componentes normalizados y la matriz chipset
 *    como terminos inmutables (dicts/listas).
 *  - Cero contaminacion entre evaluaciones concurrentes o tras excepciones.
 *  - Separacion explicita entre conclusion logica y calidad de evidencia.
 *  - Precedencia estricta: INCOMPATIBLE > POR_VERIFICAR > CONDICIONAL > VERIFICADA.
 *  - Fichas comerciales (certified = false) nunca producen VERIFICADA.
 */

:- module(smartpc_compat, [
    evaluate_configuration/2,
    evaluate_configuration_json/3,
    evaluate_stdin_json/0,
    evaluate_candidates_json/3,
    evaluate_candidates_stdin_json/0,
    aggregate_overall_status/2,
    status_rank/2
]).

:- use_module(library(lists)).
:- use_module(library(apply)).
:- use_module(library(http/json)).
:- use_module(library(time)).

% =============================================================================
% Hechos base de precedencia y roles canonicos
% =============================================================================

status_rank('INCOMPATIBLE', 4).
status_rank('POR_VERIFICAR', 3).
status_rank('CONDICIONAL', 2).
status_rank('VERIFICADA', 1).

all_pc_roles(['CPU', 'PLACA', 'RAM', 'ALMACENAMIENTO', 'GPU', 'FUENTE', 'GABINETE']).

all_rule_codes([
    'CPU_BOARD_SOCKET',
    'CPU_BOARD_CHIPSET_MATRIX',
    'CPU_BOARD_EXACT_BIOS',
    'RAM_BOARD_TYPE',
    'RAM_CPU_TYPE',
    'RAM_BOARD_CAPACITY',
    'RAM_BOARD_SLOTS',
    'RAM_BOARD_OC_SPEED',
    'STORAGE_BOARD_M2_SLOTS',
    'STORAGE_BOARD_SATA_PORTS',
    'CASE_BOARD_FORM_FACTOR',
    'CASE_GPU_LENGTH',
    'CASE_PSU_LENGTH',
    'CASE_PSU_FORM_FACTOR',
    'PSU_GPU_RECOMMENDED_W',
    'PSU_POWER_HEADROOM',
    'PSU_GPU_POWER_CONNECTORS',
    'VIDEO_OUTPUT',
    'CPU_COOLER_INCLUDED'
]).

% =============================================================================
% Puntos de entrada JSON (compartidos por Janus y subproceso controlado)
% =============================================================================

evaluate_configuration_json(InputJsonAtom, TimeoutSeconds, OutputJsonAtom) :-
    number(TimeoutSeconds),
    TimeoutSeconds > 0,
    call_with_time_limit(
        TimeoutSeconds,
        (
            atom_json_dict(InputJsonAtom, Payload, [default_tag(data)]),
            evaluate_configuration(Payload, Result),
            atom_json_dict(OutputJsonAtom, Result, [])
        )
    ).

evaluate_stdin_json :-
    call_with_time_limit(
        10.0,
        (
            json_read_dict(current_input, Payload, [default_tag(data)]),
            evaluate_configuration(Payload, Result),
            json_write_dict(current_output, Result, [width(0)]),
            nl(current_output),
            flush_output(current_output)
        )
    ).

% =============================================================================
% Evaluacion principal pura (sin estado mutable)
% =============================================================================

evaluate_candidates_json(Input, Timeout, Output) :-
    call_with_time_limit(Timeout, (
        atom_json_dict(Input, Payload, [default_tag(data)]),
        evaluate_candidate_batch(Payload, Result),
        atom_json_dict(Output, Result, [])
    )).

evaluate_candidates_stdin_json :-
    call_with_time_limit(10.0, (
        json_read_dict(current_input, Payload, [default_tag(data)]),
        evaluate_candidate_batch(Payload, Result),
        json_write_dict(current_output, Result, [width(0)]),
        nl(current_output)
    )).

evaluate_candidate_batch(Payload, result{statuses: Statuses}) :-
    maplist(candidate_status(Payload.chipset_matrix), Payload.candidates, Statuses).

candidate_status(Matrix, Candidate, Status) :-
    evaluate_all_rules(Candidate.components, Matrix, Rules, _),
    include(rule_mentions(Candidate.id), Rules, Relevant),
    (   member(Rule, Relevant),
        (Rule.status == 'INCOMPATIBLE' ; Rule.logical_conclusion == 'CONFLICTO')
    ->  Status = 'INCOMPATIBLE'
    ;   member(Conditional, Relevant), Conditional.status == 'CONDICIONAL'
    ->  Status = 'CONDICIONAL'
    ;   Status = 'POR_VERIFICAR'
    ).

rule_mentions(Id, Rule) :-
    to_atom(Id, IdAtom),
    memberchk(IdAtom, Rule.component_ids).

evaluate_configuration(Payload, Result) :-
    get_dict_default(components, Payload, [], Components),
    get_dict_default(chipset_matrix, Payload, [], ChipsetMatrix),
    evaluate_components(Components, ChipsetMatrix, Result).

evaluate_components([], _ChipsetMatrix, Result) :-
    !,
    all_pc_roles(AllRoles),
    all_rule_codes(AllRules),
    EmptyRule = rule{
        rule_code: 'CONFIGURATION_EMPTY',
        status: 'POR_VERIFICAR',
        logical_conclusion: 'INDETERMINADO',
        evidence_quality: 'INSUFICIENTE',
        component_ids: [],
        roles: [],
        explanation: 'La configuracion esta vacia; no existen componentes para evaluar compatibilidad.',
        conditions: [],
        missing_data: ['components']
    },
    Result = result{
        overall_status: 'POR_VERIFICAR',
        is_complete: false,
        present_roles: [],
        missing_roles: AllRoles,
        omitted_rules: AllRules,
        rules: [EmptyRule],
        conditions: [],
        missing_data: ['components']
    }.

evaluate_components(Components, ChipsetMatrix, Result) :-
    present_roles_list(Components, PresentRoles),
    missing_roles_list(PresentRoles, MissingRoles),
    build_completeness(Components, MissingRoles, IsComplete),
    evaluate_all_rules(Components, ChipsetMatrix, Rules, OmittedRules),
    aggregate_overall_status(Rules, OverallStatus),
    collect_rule_list_field(conditions, Rules, AllConditions),
    collect_rule_list_field(missing_data, Rules, AllMissingData),
    Result = result{
        overall_status: OverallStatus,
        is_complete: IsComplete,
        present_roles: PresentRoles,
        missing_roles: MissingRoles,
        omitted_rules: OmittedRules,
        rules: Rules,
        conditions: AllConditions,
        missing_data: AllMissingData
    }.

% =============================================================================
% Completitud y roles presentes/faltantes
% =============================================================================

present_roles_list(Components, PresentRoles) :-
    findall(RoleAtom, (
        member(Comp, Components),
        get_dict_default(role, Comp, '', RawRole),
        to_atom(RawRole, RoleAtom),
        RoleAtom \== ''
    ), RawRoles),
    dedup_preserve_order(RawRoles, PresentRoles).

missing_roles_list(PresentRoles, MissingRoles) :-
    all_pc_roles(AllRoles),
    exclude(in_list(PresentRoles), AllRoles, MissingRoles).

in_list(List, Item) :-
    memberchk(Item, List).

% Una configuracion esta completa si no faltan roles, o si el unico rol ausente es GPU
% y la CPU declara explicitamente graficos integrados (igpu == true).
build_completeness(_Components, [], true) :- !.
build_completeness(Components, ['GPU'], true) :-
    first_by_role(Components, 'CPU', Cpu),
    get_dict_default(igpu, Cpu, null, true),
    !.
build_completeness(_Components, _MissingRoles, false).

% =============================================================================
% Despacho declarativo de las 19 reglas
% =============================================================================

evaluate_all_rules(Components, ChipsetMatrix, Rules, Omitted) :-
    all_rule_codes(RuleCodes),
    dispatch_rules(RuleCodes, Components, ChipsetMatrix, Rules, Omitted).

dispatch_rules([], _Components, _Matrix, [], []).
dispatch_rules([Code | Rest], Components, Matrix, RulesOut, OmittedOut) :-
    (   evaluate_rule(Code, Components, Matrix, RuleDict)
    ->  RulesOut = [RuleDict | RestRules],
        OmittedOut = RestOmitted
    ;   RulesOut = RestRules,
        OmittedOut = [Code | RestOmitted]
    ),
    dispatch_rules(Rest, Components, Matrix, RestRules, RestOmitted).

% -----------------------------------------------------------------------------
% 1. CPU_BOARD_SOCKET
% -----------------------------------------------------------------------------
evaluate_rule('CPU_BOARD_SOCKET', Components, _Matrix, Rule) :-
    first_by_role(Components, 'CPU', Cpu),
    first_by_role(Components, 'PLACA', Board),
    comp_id(Cpu, CpuId),
    comp_id(Board, BoardId),
    get_nonnull_atom(socket, Cpu, CpuSocket),
    get_nonnull_atom(socket, Board, BoardSocket),
    !,
    (   CpuSocket \== BoardSocket
    ->  commercial_conflict_note([Cpu, Board], Note),
        format(atom(Expl),
            'Incompatibilidad fisica de socket: CPU usa ~w y la placa madre usa ~w. ~w',
            [CpuSocket, BoardSocket, Note]),
        evidence_quality_for([Cpu, Board], Eq),
        make_rule('CPU_BOARD_SOCKET', 'INCOMPATIBLE', 'CONFLICTO', Eq,
            [CpuId, BoardId], ['CPU', 'PLACA'], Expl, [], [], Rule)
    ;   evidence_capped_status([Cpu, Board], Status, Eq),
        (   Status == 'VERIFICADA'
        ->  format(atom(Expl), 'El socket fisico (~w) coincide con evidencia certificada.', [CpuSocket])
        ;   format(atom(Expl),
                'El socket fisico (~w) coincide segun ficha comercial pendiente de revision; no certifica compatibilidad oficial.',
                [CpuSocket])
        ),
        make_rule('CPU_BOARD_SOCKET', Status, 'COMPATIBLE', Eq,
            [CpuId, BoardId], ['CPU', 'PLACA'], Expl, [], [], Rule)
    ).
evaluate_rule('CPU_BOARD_SOCKET', Components, _Matrix, Rule) :-
    first_by_role(Components, 'CPU', Cpu),
    first_by_role(Components, 'PLACA', Board),
    comp_id(Cpu, CpuId),
    comp_id(Board, BoardId),
    missing_fields([pair(socket, 'cpu.socket', Cpu), pair(socket, 'board.socket', Board)], Missing),
    make_rule('CPU_BOARD_SOCKET', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
        [CpuId, BoardId], ['CPU', 'PLACA'],
        'Falta el atributo socket en la CPU o en la placa madre para evaluar compatibilidad fisica.',
        [], Missing, Rule).

% -----------------------------------------------------------------------------
% 2. CPU_BOARD_CHIPSET_MATRIX (referencia generica: NUNCA certifica VERIFICADA)
% -----------------------------------------------------------------------------
evaluate_rule('CPU_BOARD_CHIPSET_MATRIX', Components, Matrix, Rule) :-
    first_by_role(Components, 'CPU', Cpu),
    first_by_role(Components, 'PLACA', Board),
    comp_id(Cpu, CpuId),
    comp_id(Board, BoardId),
    get_nonnull_atom(socket, Cpu, CpuSocket),
    get_nonnull_atom(generacion, Cpu, CpuGen),
    get_nonnull_atom(chipset, Board, BoardChipset),
    !,
    (   chipset_matrix_match(Matrix, CpuSocket, CpuGen, BoardChipset, ReqUpdate)
    ->  (   ReqUpdate == true
        ->  format(atom(Cond),
                'La matriz generica (~w / ~w / ~w) indica que puede requerirse actualizacion previa de BIOS; confirmar modelo exacto y revision de placa.',
                [CpuSocket, CpuGen, BoardChipset]),
            format(atom(Expl),
                'Compatibilidad condicional segun matriz generica de chipset (~w + ~w en ~w): requiere verificar/actualizar BIOS.',
                [CpuGen, BoardChipset, CpuSocket]),
            make_rule('CPU_BOARD_CHIPSET_MATRIX', 'CONDICIONAL', 'CONDICIONAL',
                'MATRIZ_GENERICA_CHIPSET',
                [CpuId, BoardId], ['CPU', 'PLACA'], Expl, [Cond], [], Rule)
        ;   format(atom(Expl),
                'Coincidencia en matriz generica de chipset (~w + ~w en ~w sin aviso de BIOS). Esta matriz generica no certifica modelo, revision de PCB ni BIOS exactos.',
                [CpuGen, BoardChipset, CpuSocket]),
            make_rule('CPU_BOARD_CHIPSET_MATRIX', 'POR_VERIFICAR', 'COMPATIBLE',
                'MATRIZ_GENERICA_CHIPSET',
                [CpuId, BoardId], ['CPU', 'PLACA'], Expl, [], ['compatibilidad_cpu_placa_certificada'], Rule)
        )
    ;   format(atom(Expl),
            'No existe fila en la matriz generica para (~w, ~w, ~w). La ausencia de fila no demuestra soporte ni rechazo concluyente.',
            [CpuSocket, CpuGen, BoardChipset]),
        make_rule('CPU_BOARD_CHIPSET_MATRIX', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            [CpuId, BoardId], ['CPU', 'PLACA'], Expl, [], ['compatibilidad_cpu_chipset_row'], Rule)
    ).
evaluate_rule('CPU_BOARD_CHIPSET_MATRIX', Components, _Matrix, Rule) :-
    first_by_role(Components, 'CPU', Cpu),
    first_by_role(Components, 'PLACA', Board),
    comp_id(Cpu, CpuId),
    comp_id(Board, BoardId),
    missing_fields([
        pair(socket, 'cpu.socket', Cpu),
        pair(generacion, 'cpu.generacion', Cpu),
        pair(chipset, 'board.chipset', Board)
    ], Missing),
    make_rule('CPU_BOARD_CHIPSET_MATRIX', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
        [CpuId, BoardId], ['CPU', 'PLACA'],
        'Faltan datos (socket, generacion de CPU o chipset de placa) para consultar la matriz generica.',
        [], Missing, Rule).

% -----------------------------------------------------------------------------
% 3. CPU_BOARD_EXACT_BIOS (no evaluable sin tablas certificadas activas)
% -----------------------------------------------------------------------------
evaluate_rule('CPU_BOARD_EXACT_BIOS', Components, _Matrix, Rule) :-
    first_by_role(Components, 'CPU', Cpu),
    first_by_role(Components, 'PLACA', Board),
    comp_id(Cpu, CpuId),
    comp_id(Board, BoardId),
    (   all_certified([Cpu, Board])
    ->  make_rule('CPU_BOARD_EXACT_BIOS', 'VERIFICADA', 'COMPATIBLE', 'CERTIFICADA',
            [CpuId, BoardId], ['CPU', 'PLACA'],
            'Soporte exacto de CPU, revision de placa y BIOS respaldado por evidencia certificada.',
            [], [], Rule)
    ;   make_rule('CPU_BOARD_EXACT_BIOS', 'POR_VERIFICAR', 'NO_EVALUABLE', 'INSUFICIENTE',
            [CpuId, BoardId], ['CPU', 'PLACA'],
            'Regla no evaluable con el lote actual: faltan registros certificados de revision exacta de placa, BIOS minima y soporte oficial del fabricante.',
            [], ['board.certified_revision', 'board.min_bios_version', 'cpu_board_official_qvl'], Rule)
    ).

% -----------------------------------------------------------------------------
% 4. RAM_BOARD_TYPE
% -----------------------------------------------------------------------------
evaluate_rule('RAM_BOARD_TYPE', Components, _Matrix, Rule) :-
    components_by_role(Components, 'RAM', Rams),
    Rams \== [],
    first_by_role(Components, 'PLACA', Board),
    comp_ids([Board | Rams], Ids),
    (   get_nonnull_atom(memory_type, Board, BoardMem),
        all_have_nonnull_atom(memory_type, Rams)
    ->  (   member(Ram, Rams),
            get_nonnull_atom(memory_type, Ram, RamMem),
            RamMem \== BoardMem
        ->  commercial_conflict_note([Board | Rams], Note),
            format(atom(Expl),
                'Incompatibilidad de tecnologia RAM: memoria ~w frente a placa madre ~w. ~w',
                [RamMem, BoardMem, Note]),
            evidence_quality_for([Board | Rams], Eq),
            make_rule('RAM_BOARD_TYPE', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                Ids, ['RAM', 'PLACA'], Expl, [], [], Rule)
        ;   evidence_capped_status([Board | Rams], Status, Eq),
            format(atom(Expl),
                'El tipo de memoria (~w) coincide entre la RAM y la placa madre.',
                [BoardMem]),
            make_rule('RAM_BOARD_TYPE', Status, 'COMPATIBLE', Eq,
                Ids, ['RAM', 'PLACA'], Expl, [], [], Rule)
        )
    ;   missing_fields_multi(memory_type, 'ram.memory_type', Rams, M1),
        missing_fields([pair(memory_type, 'board.memory_type', Board)], M2),
        append(M1, M2, Missing),
        make_rule('RAM_BOARD_TYPE', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            Ids, ['RAM', 'PLACA'],
            'Falta el tipo de memoria DDR en la RAM o en la placa madre.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 5. RAM_CPU_TYPE
% -----------------------------------------------------------------------------
evaluate_rule('RAM_CPU_TYPE', Components, _Matrix, Rule) :-
    components_by_role(Components, 'RAM', Rams),
    Rams \== [],
    first_by_role(Components, 'CPU', Cpu),
    comp_ids([Cpu | Rams], Ids),
    (   get_nonempty_atom_list(memory_types, Cpu, CpuMemTypes),
        all_have_nonnull_atom(memory_type, Rams)
    ->  (   member(Ram, Rams),
            get_nonnull_atom(memory_type, Ram, RamMem),
            \+ memberchk(RamMem, CpuMemTypes)
        ->  commercial_conflict_note([Cpu | Rams], Note),
            atomic_list_concat(CpuMemTypes, '/', SupportedStr),
            format(atom(Expl),
                'Incompatibilidad de memoria con el procesador: la RAM es ~w y la CPU admite ~w. ~w',
                [RamMem, SupportedStr, Note]),
            evidence_quality_for([Cpu | Rams], Eq),
            make_rule('RAM_CPU_TYPE', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                Ids, ['RAM', 'CPU'], Expl, [], [], Rule)
        ;   evidence_capped_status([Cpu | Rams], Status, Eq),
            atomic_list_concat(CpuMemTypes, '/', SupportedStr),
            format(atom(Expl),
                'El tipo de RAM seleccionado es admitido por el controlador de memoria de la CPU (~w).',
                [SupportedStr]),
            make_rule('RAM_CPU_TYPE', Status, 'COMPATIBLE', Eq,
                Ids, ['RAM', 'CPU'], Expl, [], [], Rule)
        )
    ;   missing_fields_multi(memory_type, 'ram.memory_type', Rams, M1),
        (   get_nonempty_atom_list(memory_types, Cpu, _)
        ->  M2 = []
        ;   M2 = ['cpu.memory_types']
        ),
        append(M1, M2, Missing),
        make_rule('RAM_CPU_TYPE', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            Ids, ['RAM', 'CPU'],
            'Falta el tipo de memoria admitido por la CPU o el tipo de memoria de la RAM.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 6. RAM_BOARD_CAPACITY
% -----------------------------------------------------------------------------
evaluate_rule('RAM_BOARD_CAPACITY', Components, _Matrix, Rule) :-
    components_by_role(Components, 'RAM', Rams),
    Rams \== [],
    first_by_role(Components, 'PLACA', Board),
    comp_ids([Board | Rams], Ids),
    (   get_nonnull_number(memory_max_gb, Board, MaxGb),
        sum_qty_metric(capacity_gb, Rams, TotalGb)
    ->  (   TotalGb > MaxGb
        ->  commercial_conflict_note([Board | Rams], Note),
            format(atom(Expl),
                'La capacidad total de RAM (~g GB) supera el maximo admitido por la placa madre (~g GB). ~w',
                [TotalGb, MaxGb, Note]),
            evidence_quality_for([Board | Rams], Eq),
            make_rule('RAM_BOARD_CAPACITY', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                Ids, ['RAM', 'PLACA'], Expl, [], [], Rule)
        ;   evidence_capped_status([Board | Rams], Status, Eq),
            format(atom(Expl),
                'La capacidad total de RAM (~g GB) se encuentra dentro del limite de la placa madre (~g GB).',
                [TotalGb, MaxGb]),
            make_rule('RAM_BOARD_CAPACITY', Status, 'COMPATIBLE', Eq,
                Ids, ['RAM', 'PLACA'], Expl, [], [], Rule)
        )
    ;   missing_fields_multi(capacity_gb, 'ram.capacity_gb', Rams, M1),
        missing_fields([pair(memory_max_gb, 'board.memory_max_gb', Board)], M2),
        append(M1, M2, Missing),
        make_rule('RAM_BOARD_CAPACITY', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            Ids, ['RAM', 'PLACA'],
            'Falta la capacidad de RAM del kit o la capacidad maxima admitida por la placa madre.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 7. RAM_BOARD_SLOTS
% -----------------------------------------------------------------------------
evaluate_rule('RAM_BOARD_SLOTS', Components, _Matrix, Rule) :-
    components_by_role(Components, 'RAM', Rams),
    Rams \== [],
    first_by_role(Components, 'PLACA', Board),
    comp_ids([Board | Rams], Ids),
    (   get_nonnull_number(memory_slots, Board, MaxSlots),
        sum_qty_metric(modules, Rams, TotalModules)
    ->  (   TotalModules > MaxSlots
        ->  commercial_conflict_note([Board | Rams], Note),
            format(atom(Expl),
                'El total de modulos RAM (~g) supera las ranuras disponibles en la placa madre (~g). ~w',
                [TotalModules, MaxSlots, Note]),
            evidence_quality_for([Board | Rams], Eq),
            make_rule('RAM_BOARD_SLOTS', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                Ids, ['RAM', 'PLACA'], Expl, [], [], Rule)
        ;   evidence_capped_status([Board | Rams], Status, Eq),
            format(atom(Expl),
                'El total de modulos RAM (~g) cabe en las ranuras disponibles de la placa madre (~g).',
                [TotalModules, MaxSlots]),
            make_rule('RAM_BOARD_SLOTS', Status, 'COMPATIBLE', Eq,
                Ids, ['RAM', 'PLACA'], Expl, [], [], Rule)
        )
    ;   missing_fields_multi(modules, 'ram.modules', Rams, M1),
        missing_fields([pair(memory_slots, 'board.memory_slots', Board)], M2),
        append(M1, M2, Missing),
        make_rule('RAM_BOARD_SLOTS', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            Ids, ['RAM', 'PLACA'],
            'Falta la cantidad de modulos del kit RAM o el numero de ranuras de la placa madre.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 8. RAM_BOARD_OC_SPEED
% -----------------------------------------------------------------------------
evaluate_rule('RAM_BOARD_OC_SPEED', Components, _Matrix, Rule) :-
    components_by_role(Components, 'RAM', Rams),
    Rams \== [],
    first_by_role(Components, 'PLACA', Board),
    comp_ids([Board | Rams], Ids),
    (   get_nonnull_number(memory_oc_mts, Board, MaxMts),
        max_metric(speed_mts, Rams, MaxRamMts)
    ->  (   MaxRamMts > MaxMts
        ->  format(atom(Cond),
                'La RAM (~g MT/s) supera la velocidad OC publicada de la placa (~g MT/s) y operara limitada.',
                [MaxRamMts, MaxMts]),
            evidence_quality_for([Board | Rams], Eq),
            make_rule('RAM_BOARD_OC_SPEED', 'CONDICIONAL', 'CONDICIONAL', Eq,
                Ids, ['RAM', 'PLACA'], Cond, [Cond], [], Rule)
        ;   evidence_capped_status([Board | Rams], Status, Eq),
            format(atom(Expl),
                'La velocidad de la RAM (~g MT/s) no supera la velocidad OC publicada de la placa (~g MT/s).',
                [MaxRamMts, MaxMts]),
            make_rule('RAM_BOARD_OC_SPEED', Status, 'COMPATIBLE', Eq,
                Ids, ['RAM', 'PLACA'], Expl, [], [], Rule)
        )
    ;   missing_fields_multi(speed_mts, 'ram.speed_mts', Rams, M1),
        missing_fields([pair(memory_oc_mts, 'board.memory_oc_mts', Board)], M2),
        append(M1, M2, Missing),
        make_rule('RAM_BOARD_OC_SPEED', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            Ids, ['RAM', 'PLACA'],
            'Falta la velocidad publicada de la RAM o la velocidad OC maxima de la placa madre.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 9. STORAGE_BOARD_M2_SLOTS
% -----------------------------------------------------------------------------
evaluate_rule('STORAGE_BOARD_M2_SLOTS', Components, _Matrix, Rule) :-
    components_by_role(Components, 'ALMACENAMIENTO', Drives),
    Drives \== [],
    first_by_role(Components, 'PLACA', Board),
    comp_ids([Board | Drives], Ids),
    (   all_have_nonnull_atom(storage_bus, Drives),
        get_nonnull_number(m2_slots, Board, MaxM2)
    ->  sum_storage_bus('M2', Drives, UsedM2),
        (   UsedM2 > MaxM2
        ->  commercial_conflict_note([Board | Drives], Note),
            format(atom(Expl),
                'Las unidades M.2 seleccionadas (~g) superan las ranuras M.2 de la placa madre (~g). ~w',
                [UsedM2, MaxM2, Note]),
            evidence_quality_for([Board | Drives], Eq),
            make_rule('STORAGE_BOARD_M2_SLOTS', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                Ids, ['ALMACENAMIENTO', 'PLACA'], Expl, [], [], Rule)
        ;   evidence_capped_status([Board | Drives], Status, Eq),
            format(atom(Expl),
                'Las unidades M.2 seleccionadas (~g) caben en las ranuras M.2 de la placa madre (~g).',
                [UsedM2, MaxM2]),
            make_rule('STORAGE_BOARD_M2_SLOTS', Status, 'COMPATIBLE', Eq,
                Ids, ['ALMACENAMIENTO', 'PLACA'], Expl, [], [], Rule)
        )
    ;   missing_fields_multi(storage_bus, 'storage.form_factor_or_interface', Drives, M1),
        missing_fields([pair(m2_slots, 'board.m2_slots', Board)], M2),
        append(M1, M2, Missing),
        make_rule('STORAGE_BOARD_M2_SLOTS', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            Ids, ['ALMACENAMIENTO', 'PLACA'],
            'Faltan datos de interfaz de almacenamiento o ranuras M.2 de la placa madre.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 10. STORAGE_BOARD_SATA_PORTS
% -----------------------------------------------------------------------------
evaluate_rule('STORAGE_BOARD_SATA_PORTS', Components, _Matrix, Rule) :-
    components_by_role(Components, 'ALMACENAMIENTO', Drives),
    Drives \== [],
    first_by_role(Components, 'PLACA', Board),
    comp_ids([Board | Drives], Ids),
    (   all_have_nonnull_atom(storage_bus, Drives),
        get_nonnull_number(sata_ports, Board, MaxSata)
    ->  sum_storage_bus('SATA', Drives, UsedSata),
        (   UsedSata > MaxSata
        ->  commercial_conflict_note([Board | Drives], Note),
            format(atom(Expl),
                'Las unidades SATA seleccionadas (~g) superan los puertos SATA de la placa madre (~g). ~w',
                [UsedSata, MaxSata, Note]),
            evidence_quality_for([Board | Drives], Eq),
            make_rule('STORAGE_BOARD_SATA_PORTS', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                Ids, ['ALMACENAMIENTO', 'PLACA'], Expl, [], [], Rule)
        ;   evidence_capped_status([Board | Drives], Status, Eq),
            format(atom(Expl),
                'Las unidades SATA seleccionadas (~g) caben en los puertos SATA de la placa madre (~g).',
                [UsedSata, MaxSata]),
            make_rule('STORAGE_BOARD_SATA_PORTS', Status, 'COMPATIBLE', Eq,
                Ids, ['ALMACENAMIENTO', 'PLACA'], Expl, [], [], Rule)
        )
    ;   missing_fields_multi(storage_bus, 'storage.form_factor_or_interface', Drives, M1),
        missing_fields([pair(sata_ports, 'board.sata_ports', Board)], M2),
        append(M1, M2, Missing),
        make_rule('STORAGE_BOARD_SATA_PORTS', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            Ids, ['ALMACENAMIENTO', 'PLACA'],
            'Faltan datos de interfaz de almacenamiento o puertos SATA de la placa madre.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 11. CASE_BOARD_FORM_FACTOR
% -----------------------------------------------------------------------------
evaluate_rule('CASE_BOARD_FORM_FACTOR', Components, _Matrix, Rule) :-
    first_by_role(Components, 'GABINETE', Case),
    first_by_role(Components, 'PLACA', Board),
    comp_id(Case, CaseId),
    comp_id(Board, BoardId),
    (   get_nonnull_atom(form_factor, Board, BoardFF),
        get_nonempty_atom_list(supported_form_factors, Case, CaseFFs)
    ->  (   memberchk(BoardFF, CaseFFs)
        ->  evidence_capped_status([Case, Board], Status, Eq),
            format(atom(Expl),
                'El gabinete declara soporte para el factor de forma ~w de la placa madre.',
                [BoardFF]),
            make_rule('CASE_BOARD_FORM_FACTOR', Status, 'COMPATIBLE', Eq,
                [CaseId, BoardId], ['GABINETE', 'PLACA'], Expl, [], [], Rule)
        ;   commercial_conflict_note([Case, Board], Note),
            atomic_list_concat(CaseFFs, ', ', AllowedStr),
            format(atom(Expl),
                'El gabinete solo declara soporte para (~w) y la placa madre es ~w. ~w',
                [AllowedStr, BoardFF, Note]),
            evidence_quality_for([Case, Board], Eq),
            make_rule('CASE_BOARD_FORM_FACTOR', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                [CaseId, BoardId], ['GABINETE', 'PLACA'], Expl, [], [], Rule)
        )
    ;   missing_fields([pair(form_factor, 'board.form_factor', Board)], M1),
        (   get_nonempty_atom_list(supported_form_factors, Case, _)
        ->  M2 = []
        ;   M2 = ['case.supported_form_factors']
        ),
        append(M1, M2, Missing),
        make_rule('CASE_BOARD_FORM_FACTOR', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            [CaseId, BoardId], ['GABINETE', 'PLACA'],
            'Falta el factor de forma de la placa madre o los formatos admitidos por el gabinete.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 12. CASE_GPU_LENGTH
% -----------------------------------------------------------------------------
evaluate_rule('CASE_GPU_LENGTH', Components, _Matrix, Rule) :-
    first_by_role(Components, 'GABINETE', Case),
    first_by_role(Components, 'GPU', Gpu),
    comp_id(Case, CaseId),
    comp_id(Gpu, GpuId),
    (   get_nonnull_number(length_mm, Gpu, GpuLen),
        get_nonnull_number(gpu_max_length_mm, Case, MaxLen)
    ->  (   GpuLen > MaxLen
        ->  commercial_conflict_note([Case, Gpu], Note),
            format(atom(Expl),
                'La tarjeta grafica (~g mm) excede el largo maximo admitido por el gabinete (~g mm). ~w',
                [GpuLen, MaxLen, Note]),
            evidence_quality_for([Case, Gpu], Eq),
            make_rule('CASE_GPU_LENGTH', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                [CaseId, GpuId], ['GABINETE', 'GPU'], Expl, [], [], Rule)
        ;   evidence_capped_status([Case, Gpu], Status, Eq),
            format(atom(Expl),
                'El largo de la tarjeta grafica (~g mm) entra dentro del limite del gabinete (~g mm).',
                [GpuLen, MaxLen]),
            make_rule('CASE_GPU_LENGTH', Status, 'COMPATIBLE', Eq,
                [CaseId, GpuId], ['GABINETE', 'GPU'], Expl, [], [], Rule)
        )
    ;   missing_fields([
            pair(length_mm, 'gpu.length_mm', Gpu),
            pair(gpu_max_length_mm, 'case.gpu_max_length_mm', Case)
        ], Missing),
        make_rule('CASE_GPU_LENGTH', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            [CaseId, GpuId], ['GABINETE', 'GPU'],
            'Falta el largo de la GPU o el largo maximo de GPU admitido por el gabinete.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 13. CASE_PSU_LENGTH
% -----------------------------------------------------------------------------
evaluate_rule('CASE_PSU_LENGTH', Components, _Matrix, Rule) :-
    first_by_role(Components, 'GABINETE', Case),
    first_by_role(Components, 'FUENTE', Psu),
    comp_id(Case, CaseId),
    comp_id(Psu, PsuId),
    (   get_nonnull_number(length_mm, Psu, PsuLen),
        get_nonnull_number(psu_max_length_mm, Case, MaxLen)
    ->  (   PsuLen > MaxLen
        ->  commercial_conflict_note([Case, Psu], Note),
            format(atom(Expl),
                'La fuente de poder (~g mm) excede la profundidad maxima del gabinete (~g mm). ~w',
                [PsuLen, MaxLen, Note]),
            evidence_quality_for([Case, Psu], Eq),
            make_rule('CASE_PSU_LENGTH', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                [CaseId, PsuId], ['GABINETE', 'FUENTE'], Expl, [], [], Rule)
        ;   evidence_capped_status([Case, Psu], Status, Eq),
            format(atom(Expl),
                'El largo de la fuente de poder (~g mm) entra dentro del limite del gabinete (~g mm).',
                [PsuLen, MaxLen]),
            make_rule('CASE_PSU_LENGTH', Status, 'COMPATIBLE', Eq,
                [CaseId, PsuId], ['GABINETE', 'FUENTE'], Expl, [], [], Rule)
        )
    ;   missing_fields([
            pair(length_mm, 'psu.length_mm', Psu),
            pair(psu_max_length_mm, 'case.psu_max_length_mm', Case)
        ], Missing),
        make_rule('CASE_PSU_LENGTH', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            [CaseId, PsuId], ['GABINETE', 'FUENTE'],
            'Falta el largo de la fuente o la profundidad maxima de fuente del gabinete.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 14. CASE_PSU_FORM_FACTOR (no evaluable en el lote actual: atributo ausente en gabinetes)
% -----------------------------------------------------------------------------
evaluate_rule('CASE_PSU_FORM_FACTOR', Components, _Matrix, Rule) :-
    first_by_role(Components, 'GABINETE', Case),
    first_by_role(Components, 'FUENTE', Psu),
    comp_id(Case, CaseId),
    comp_id(Psu, PsuId),
    (   get_nonnull_atom(psu_form_factor, Psu, PsuFF),
        get_nonempty_atom_list(supported_psu_form_factors, Case, CasePsuFFs)
    ->  (   memberchk(PsuFF, CasePsuFFs)
        ->  evidence_capped_status([Case, Psu], Status, Eq),
            format(atom(Expl), 'El gabinete admite fuentes de formato ~w.', [PsuFF]),
            make_rule('CASE_PSU_FORM_FACTOR', Status, 'COMPATIBLE', Eq,
                [CaseId, PsuId], ['GABINETE', 'FUENTE'], Expl, [], [], Rule)
        ;   commercial_conflict_note([Case, Psu], Note),
            format(atom(Expl),
                'El gabinete no declara soporte para fuentes de formato ~w. ~w',
                [PsuFF, Note]),
            evidence_quality_for([Case, Psu], Eq),
            make_rule('CASE_PSU_FORM_FACTOR', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                [CaseId, PsuId], ['GABINETE', 'FUENTE'], Expl, [], [], Rule)
        )
    ;   make_rule('CASE_PSU_FORM_FACTOR', 'POR_VERIFICAR', 'NO_EVALUABLE', 'INSUFICIENTE',
            [CaseId, PsuId], ['GABINETE', 'FUENTE'],
            'Regla no evaluable: el catalogo de gabinetes no registra el formato de fuente admitido (ATX/SFX).',
            [], ['case.supported_psu_form_factors'], Rule)
    ).

% -----------------------------------------------------------------------------
% 15. PSU_GPU_RECOMMENDED_W (potencia continua de fuente vs fuente recomendada por GPU)
% -----------------------------------------------------------------------------
evaluate_rule('PSU_GPU_RECOMMENDED_W', Components, _Matrix, Rule) :-
    first_by_role(Components, 'FUENTE', Psu),
    first_by_role(Components, 'GPU', Gpu),
    comp_id(Psu, PsuId),
    comp_id(Gpu, GpuId),
    (   get_nonnull_number(psu_continuous_w, Psu, PsuW),
        get_nonnull_number(gpu_recommended_psu_w, Gpu, RecW)
    ->  (   PsuW < RecW
        ->  commercial_conflict_note([Psu, Gpu], Note),
            format(atom(Expl),
                'La fuente entrega ~g W continuos y la GPU indica una fuente recomendada de ~g W. ~w',
                [PsuW, RecW, Note]),
            evidence_quality_for([Psu, Gpu], Eq),
            make_rule('PSU_GPU_RECOMMENDED_W', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                [PsuId, GpuId], ['FUENTE', 'GPU'], Expl, [], [], Rule)
        ;   evidence_capped_status([Psu, Gpu], Status, Eq),
            format(atom(Expl),
                'La potencia continua de la fuente (~g W) cumple la recomendacion publicada por la GPU (~g W).',
                [PsuW, RecW]),
            make_rule('PSU_GPU_RECOMMENDED_W', Status, 'COMPATIBLE', Eq,
                [PsuId, GpuId], ['FUENTE', 'GPU'], Expl, [], [], Rule)
        )
    ;   missing_fields([
            pair(psu_continuous_w, 'psu.continuous_w', Psu),
            pair(gpu_recommended_psu_w, 'gpu.recommended_psu_w', Gpu)
        ], Missing),
        make_rule('PSU_GPU_RECOMMENDED_W', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            [PsuId, GpuId], ['FUENTE', 'GPU'],
            'Falta la potencia continua de la fuente o la fuente recomendada por el fabricante de la GPU.',
            [], Missing, Rule)
    ).

% -----------------------------------------------------------------------------
% 16. PSU_POWER_HEADROOM (sin sustituir datos ausentes ni mezclar TDP/base con max)
% -----------------------------------------------------------------------------
evaluate_rule('PSU_POWER_HEADROOM', Components, _Matrix, Rule) :-
    first_by_role(Components, 'FUENTE', Psu),
    power_consumer_components(Components, Consumers),
    Consumers \== [],
    comp_ids([Psu | Consumers], Ids),
    collect_power_loads(Consumers, KnownLoadW, MissingLoadFields),
    (   get_nonnull_number(psu_continuous_w, Psu, PsuW),
        MissingLoadFields == [],
        KnownLoadW > 0
    ->  MarginW is KnownLoadW * 1.25,
        (   PsuW < KnownLoadW
        ->  commercial_conflict_note([Psu | Consumers], Note),
            format(atom(Expl),
                'Deficit de potencia: la fuente entrega ~g W continuos frente a una carga maxima sumada de ~g W. ~w',
                [PsuW, KnownLoadW, Note]),
            evidence_quality_for([Psu | Consumers], Eq),
            make_rule('PSU_POWER_HEADROOM', 'INCOMPATIBLE', 'CONFLICTO', Eq,
                Ids, ['FUENTE'], Expl, [], [], Rule)
        ;   PsuW < MarginW
        ->  format(atom(Cond),
                'Margen electrico ajustado: fuente de ~g W frente a carga sumada de ~g W (margen recomendado >= 25%: ~1f W).',
                [PsuW, KnownLoadW, MarginW]),
            evidence_quality_for([Psu | Consumers], Eq),
            make_rule('PSU_POWER_HEADROOM', 'CONDICIONAL', 'CONDICIONAL', Eq,
                Ids, ['FUENTE'], Cond, [Cond], [], Rule)
        ;   evidence_capped_status([Psu | Consumers], Status, Eq),
            format(atom(Expl),
                'La fuente (~g W continuos) cubre la carga sumada publicada (~g W) con margen >= 25%.',
                [PsuW, KnownLoadW]),
            make_rule('PSU_POWER_HEADROOM', Status, 'COMPATIBLE', Eq,
                Ids, ['FUENTE'], Expl, [], [], Rule)
        )
    ;   missing_fields([pair(psu_continuous_w, 'psu.continuous_w', Psu)], PsuMissing),
        append(PsuMissing, MissingLoadFields, AllMissing),
        make_rule('PSU_POWER_HEADROOM', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            Ids, ['FUENTE'],
            'No se puede certificar suficiencia electrica: faltan magnitudes publicadas de potencia maxima/consumo en uno o mas componentes (no se sustituyen con estimaciones).',
            [], AllMissing, Rule)
    ).

% -----------------------------------------------------------------------------
% 17. PSU_GPU_POWER_CONNECTORS (no evaluable sin conteo estructurado)
% -----------------------------------------------------------------------------
evaluate_rule('PSU_GPU_POWER_CONNECTORS', Components, _Matrix, Rule) :-
    first_by_role(Components, 'FUENTE', Psu),
    first_by_role(Components, 'GPU', Gpu),
    comp_id(Psu, PsuId),
    comp_id(Gpu, GpuId),
    make_rule('PSU_GPU_POWER_CONNECTORS', 'POR_VERIFICAR', 'NO_EVALUABLE', 'INSUFICIENTE',
        [PsuId, GpuId], ['FUENTE', 'GPU'],
        'Regla no evaluable automaticamente: los conectores de energia de PSU y GPU solo estan en texto comercial libre, sin conteo estructurado por tipo (8-pin PCIe / 12VHPWR).',
        ['Verificar manualmente que los conectores PCIe/12VHPWR de la fuente coincidan con los requeridos por la GPU.'],
        ['psu.structured_power_connectors', 'gpu.structured_power_connectors'], Rule).

% -----------------------------------------------------------------------------
% 18. VIDEO_OUTPUT
% -----------------------------------------------------------------------------
evaluate_rule('VIDEO_OUTPUT', Components, _Matrix, Rule) :-
    first_by_role(Components, 'CPU', Cpu),
    comp_id(Cpu, CpuId),
    (   first_by_role(Components, 'GPU', Gpu)
    ->  comp_id(Gpu, GpuId),
        evidence_capped_status([Cpu, Gpu], Status, Eq),
        make_rule('VIDEO_OUTPUT', Status, 'COMPATIBLE', Eq,
            [CpuId, GpuId], ['CPU', 'GPU'],
            'La configuracion incluye tarjeta grafica dedicada para salida de video.',
            [], [], Rule)
    ;   get_dict_default(igpu, Cpu, null, IgpuVal),
        (   IgpuVal == true
        ->  evidence_capped_status([Cpu], Status, Eq),
            make_rule('VIDEO_OUTPUT', Status, 'COMPATIBLE', Eq,
                [CpuId], ['CPU'],
                'El procesador declara graficos integrados (iGPU), permitiendo salida de video sin GPU dedicada.',
                [], [], Rule)
        ;   IgpuVal == false
        ->  Cond = 'El procesador no cuenta con graficos integrados (iGPU); se requiere una tarjeta grafica dedicada para obtener salida de video.',
            evidence_quality_for([Cpu], Eq),
            make_rule('VIDEO_OUTPUT', 'CONDICIONAL', 'CONDICIONAL', Eq,
                [CpuId], ['CPU'], Cond, [Cond], [], Rule)
        ;   make_rule('VIDEO_OUTPUT', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
                [CpuId], ['CPU'],
                'No se conoce si el procesador incluye graficos integrados (iGPU) y no hay GPU dedicada seleccionada.',
                [], ['cpu.igpu'], Rule)
        )
    ).

% -----------------------------------------------------------------------------
% 19. CPU_COOLER_INCLUDED
% -----------------------------------------------------------------------------
evaluate_rule('CPU_COOLER_INCLUDED', Components, _Matrix, Rule) :-
    first_by_role(Components, 'CPU', Cpu),
    comp_id(Cpu, CpuId),
    get_dict_default(cooler_included, Cpu, null, CoolerInc),
    (   CoolerInc == true
    ->  evidence_capped_status([Cpu], Status, Eq),
        make_rule('CPU_COOLER_INCLUDED', Status, 'COMPATIBLE', Eq,
            [CpuId], ['CPU'],
            'El procesador declara incluir disipador de fabrica.',
            [], [], Rule)
    ;   CoolerInc == false
    ->  Cond = 'El procesador no incluye disipador de fabrica; el catalogo actual no registra refrigeracion dedicada, por lo que requiere disipador compatible aparte.',
        evidence_quality_for([Cpu], Eq),
        make_rule('CPU_COOLER_INCLUDED', 'CONDICIONAL', 'CONDICIONAL', Eq,
            [CpuId], ['CPU'], Cond, [Cond], ['cooler.catalog_unavailable'], Rule)
    ;   make_rule('CPU_COOLER_INCLUDED', 'POR_VERIFICAR', 'INDETERMINADO', 'INSUFICIENTE',
            [CpuId], ['CPU'],
            'No consta si el procesador incluye disipador de fabrica.',
            [], ['cpu.cooler_included'], Rule)
    ).

% =============================================================================
% Agregacion de precedencia y auxiliares puros
% =============================================================================

aggregate_overall_status([], 'POR_VERIFICAR') :- !.
aggregate_overall_status([First | Rest], Overall) :-
    get_dict(status, First, FirstStatus),
    aggregate_overall_status_acc(Rest, FirstStatus, Overall).

aggregate_overall_status_acc([], Acc, Acc).
aggregate_overall_status_acc([Rule | Rest], Acc, Final) :-
    get_dict(status, Rule, St),
    higher_precedence(St, Acc, Next),
    aggregate_overall_status_acc(Rest, Next, Final).

higher_precedence(A, B, Winner) :-
    status_rank(A, RA),
    status_rank(B, RB),
    (   RA >= RB -> Winner = A ; Winner = B ).

evidence_capped_status(Comps, 'VERIFICADA', 'CERTIFICADA') :-
    all_certified(Comps),
    !.
evidence_capped_status(_Comps, 'POR_VERIFICAR', 'COMERCIAL_POR_VERIFICAR').

evidence_quality_for(Comps, 'CERTIFICADA') :-
    all_certified(Comps),
    !.
evidence_quality_for(_Comps, 'COMERCIAL_POR_VERIFICAR').

all_certified([]).
all_certified([C | Rest]) :-
    get_dict_default(certified, C, false, true),
    all_certified(Rest).

commercial_conflict_note(Comps, '') :-
    all_certified(Comps),
    !.
commercial_conflict_note(_Comps, '(Basado en datos de catalogo comercial pendientes de revision).').

chipset_matrix_match(Matrix, Socket, Gen, Chipset, ReqUpdate) :-
    member(Row, Matrix),
    get_nonnull_atom(socket, Row, Socket),
    get_nonnull_atom(generacion, Row, Gen),
    get_nonnull_atom(chipset, Row, Chipset),
    get_dict_default(requiere_actualizacion, Row, false, ReqUpdate),
    !.

power_consumer_components(Components, Consumers) :-
    include(is_power_consumer, Components, Consumers).

is_power_consumer(Comp) :-
    get_dict_default(role, Comp, '', RawRole),
    to_atom(RawRole, Role),
    memberchk(Role, ['CPU', 'GPU', 'PLACA', 'RAM', 'ALMACENAMIENTO']).

collect_power_loads([], 0, []).
collect_power_loads([Comp | Rest], TotalW, MissingOut) :-
    get_dict_default(role, Comp, '', RawRole),
    to_atom(RawRole, Role),
    get_dict_default(quantity, Comp, 1, Qty),
    role_power_field(Role, Field, Label),
    collect_power_loads(Rest, RestW, RestMissing),
    (   get_nonnull_number(Field, Comp, Watts)
    ->  TotalW is RestW + (Watts * Qty),
        MissingOut = RestMissing
    ;   TotalW = RestW,
        MissingOut = [Label | RestMissing]
    ).

role_power_field('CPU', cpu_max_w, 'cpu.max_w').
role_power_field('GPU', gpu_board_w, 'gpu.board_w').
role_power_field('PLACA', board_estimated_w, 'board.estimated_w').
role_power_field('RAM', component_power_w, 'ram.power_w').
role_power_field('ALMACENAMIENTO', component_power_w, 'storage.power_w').

make_rule(Code, Status, Conclusion, EvidenceQ, CompIds, Roles, Expl, Conds, Missing, Dict) :-
    dedup_preserve_order(CompIds, UniqueIds),
    dedup_preserve_order(Conds, UniqueConds),
    dedup_preserve_order(Missing, UniqueMissing),
    Dict = rule{
        rule_code: Code,
        status: Status,
        logical_conclusion: Conclusion,
        evidence_quality: EvidenceQ,
        component_ids: UniqueIds,
        roles: Roles,
        explanation: Expl,
        conditions: UniqueConds,
        missing_data: UniqueMissing
    }.

first_by_role(Components, RoleAtom, Comp) :-
    member(Comp, Components),
    get_dict_default(role, Comp, '', RawRole),
    to_atom(RawRole, RoleAtom),
    !.

components_by_role(Components, RoleAtom, Matches) :-
    findall(Comp, (
        member(Comp, Components),
        get_dict_default(role, Comp, '', RawRole),
        to_atom(RawRole, RoleAtom)
    ), Matches).

comp_id(Comp, IdAtom) :-
    get_dict_default(id, Comp, '', Raw),
    to_atom(Raw, IdAtom).

comp_ids([], []).
comp_ids([C | Rest], [Id | RestIds]) :-
    comp_id(C, Id),
    comp_ids(Rest, RestIds).

get_dict_default(Key, Dict, _Default, Val) :-
    is_dict(Dict),
    get_dict(Key, Dict, Val),
    !.
get_dict_default(_Key, _Dict, Default, Default).

get_nonnull_atom(Key, Dict, AtomVal) :-
    get_dict_default(Key, Dict, null, Raw),
    Raw \== null,
    Raw \== '',
    Raw \== "",
    to_atom(Raw, AtomVal).

get_nonnull_number(Key, Dict, NumVal) :-
    get_dict_default(Key, Dict, null, Raw),
    number(Raw),
    NumVal = Raw.

get_nonempty_atom_list(Key, Dict, AtomList) :-
    get_dict_default(Key, Dict, null, RawList),
    is_list(RawList),
    RawList \== [],
    maplist(to_atom, RawList, AtomList).

all_have_nonnull_atom(_Key, []).
all_have_nonnull_atom(Key, [C | Rest]) :-
    get_nonnull_atom(Key, C, _),
    all_have_nonnull_atom(Key, Rest).

sum_qty_metric(_Key, [], 0).
sum_qty_metric(Key, [C | Rest], Total) :-
    get_nonnull_number(Key, C, Val),
    get_dict_default(quantity, C, 1, Qty),
    sum_qty_metric(Key, Rest, RestTotal),
    Total is RestTotal + (Val * Qty).

max_metric(Key, [C], Val) :-
    !,
    get_nonnull_number(Key, C, Val).
max_metric(Key, [C | Rest], MaxVal) :-
    get_nonnull_number(Key, C, Val),
    max_metric(Key, Rest, RestMax),
    MaxVal is max(Val, RestMax).

sum_storage_bus(_Bus, [], 0).
sum_storage_bus(Bus, [C | Rest], Total) :-
    sum_storage_bus(Bus, Rest, RestTotal),
    (   get_nonnull_atom(storage_bus, C, Bus)
    ->  get_dict_default(quantity, C, 1, Qty),
        Total is RestTotal + Qty
    ;   Total = RestTotal
    ).

missing_fields([], []).
missing_fields([pair(Key, Label, Comp) | Rest], Out) :-
    missing_fields(Rest, RestMissing),
    (   get_dict_default(Key, Comp, null, Val),
        Val \== null,
        Val \== '',
        Val \== ""
    ->  Out = RestMissing
    ;   Out = [Label | RestMissing]
    ).

missing_fields_multi(Key, Label, Comps, Missing) :-
    (   all_have_value(Key, Comps)
    ->  Missing = []
    ;   Missing = [Label]
    ).

all_have_value(_Key, []).
all_have_value(Key, [C | Rest]) :-
    get_dict_default(Key, C, null, Val),
    Val \== null,
    Val \== '',
    Val \== "",
    all_have_value(Key, Rest).

collect_rule_list_field(Field, Rules, UniqueItems) :-
    findall(Item, (
        member(Rule, Rules),
        get_dict_default(Field, Rule, [], List),
        member(Item, List)
    ), Raw),
    dedup_preserve_order(Raw, UniqueItems).

dedup_preserve_order(List, Result) :-
    dedup_acc(List, [], Result).

dedup_acc([], _Seen, []).
dedup_acc([H | T], Seen, Result) :-
    (   memberchk(H, Seen)
    ->  dedup_acc(T, Seen, Result)
    ;   Result = [H | Rest],
        dedup_acc(T, [H | Seen], Rest)
    ).

to_atom(X, A) :-
    atom(X), !, A = X.
to_atom(X, A) :-
    string(X), !, atom_string(A, X).
to_atom(X, A) :-
    number(X), !, atom_number(A, X).
