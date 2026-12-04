/*  SmartPC — Motor Declarativo de Recomendacion por Presupuesto en SWI-Prolog (Fase 5A)
 *
 *  Diseno puro y sin estado global (sin predicados dinamicos assertz/retract):
 *  - Recibe candidatos normalizados, perfil, matriz chipset y presupuesto en centimos enteros.
 *  - Realiza busqueda declarativa por restricciones con poda de cota inferior exacta (enteros)
 *    y limite explicito de nodos y tiempo.
 *  - Reutiliza directamente smartpc_compat:evaluate_configuration/2; ninguna alternativa con
 *    conflicto explicito (INCOMPATIBLE / CONFLICTO) puede resultar recomendada.
 *  - Nunca afirma compatibilidad certificada sobre fichas comerciales ni inventa atributos.
 */

:- module(smartpc_recommend, [
    recommend_configurations/2,
    recommend_configurations_json/3,
    recommend_stdin_json/0
]).

:- use_module(library(lists)).
:- use_module(library(http/json)).
:- use_module(library(time)).
:- use_module(compatibility).

% =============================================================================
% Puntos de entrada JSON (compartidos por Janus y subproceso controlado)
% =============================================================================

recommend_configurations_json(InputJsonAtom, TimeoutSeconds, OutputJsonAtom) :-
    number(TimeoutSeconds),
    TimeoutSeconds > 0,
    call_with_time_limit(
        TimeoutSeconds,
        (
            atom_json_dict(InputJsonAtom, Payload, [default_tag(data)]),
            recommend_configurations(Payload, Result),
            atom_json_dict(OutputJsonAtom, Result, [])
        )
    ).

recommend_stdin_json :-
    call_with_time_limit(
        10.0,
        (
            json_read_dict(current_input, Payload, [default_tag(data)]),
            recommend_configurations(Payload, Result),
            json_write_dict(current_output, Result, [width(0)]),
            nl(current_output),
            flush_output(current_output)
        )
    ).

% =============================================================================
% Busqueda declarativa acotada principal (100 % pura, estado enhebrado)
% =============================================================================

recommend_configurations(Payload, Result) :-
    get_dict_def(budget_cents, Payload, 0, BudgetCents),
    get_dict_def(max_alternatives, Payload, 3, RawMaxAlt),
    MaxAlt is max(1, min(3, RawMaxAlt)),
    get_dict_def(max_nodes, Payload, 15000, RawMaxNodes),
    MaxNodes is max(1, RawMaxNodes),
    get_dict_def(soft_time_limit_seconds, Payload, 4.0, SoftLimitSec),
    get_dict_def(profile, Payload, data{}, Profile),
    get_dict_def(candidates, Payload, data{}, Candidates),
    get_dict_def(chipset_matrix, Payload, [], ChipsetMatrix),

    get_role_pool('CPU', Candidates, Cpus),
    get_role_pool('PLACA', Candidates, Boards),
    get_role_pool('RAM', Candidates, Rams),
    get_role_pool('ALMACENAMIENTO', Candidates, Storages),
    get_role_pool('GPU', Candidates, Gpus),
    get_role_pool('FUENTE', Candidates, Psus),
    get_role_pool('GABINETE', Candidates, Cases),

    profile_requires_gpu(Profile, GpuRequired),
    get_dict_def(ram_minima_gb, Profile, 0, RamMinGb),
    get_dict_def(rules, Profile, [], ProfileRules),

    (   missing_required_pool(Cpus, Boards, Rams, Storages, Gpus, Psus, Cases, GpuRequired)
    ->  Result = rec_result{
            proposals: [],
            nodes_explored: 0,
            valid_combinations_found: 0,
            search_truncated: false,
            stop_reason: 'INSUFFICIENT_CATALOG'
        }
    ;   min_ram_feasible_cost(Rams, RamMinGb, MinRamCents)
    ->  min_pool_price(Boards, MinBoardCents),
        min_pool_price(Storages, MinStorageCents),
        min_pool_price(Psus, MinPsuCents),
        min_pool_price(Cases, MinCaseCents),
        (   GpuRequired == true
        ->  min_pool_price(Gpus, MinGpuReqCents)
        ;   MinGpuReqCents = 0
        ),
        Bounds = bounds{
            min_board: MinBoardCents,
            min_ram: MinRamCents,
            min_gpu_req: MinGpuReqCents,
            min_case: MinCaseCents,
            min_psu: MinPsuCents,
            min_storage: MinStorageCents
        },
        get_time(NowEpoch),
        DeadlineEpoch is NowEpoch + SoftLimitSec,
        PoolCap is max(24, MaxAlt * 10),
        Ctx = ctx{
            budget: BudgetCents,
            max_nodes: MaxNodes,
            deadline: DeadlineEpoch,
            pool_cap: PoolCap,
            gpu_required: GpuRequired,
            ram_min_gb: RamMinGb,
            profile_rules: ProfileRules,
            boards: Boards,
            rams: Rams,
            storages: Storages,
            gpus: Gpus,
            psus: Psus,
            cases: Cases,
            matrix: ChipsetMatrix,
            bounds: Bounds
        },
        InitState = st(0, 0, false, 'EXHAUSTED', []),
        search_cpus(Cpus, Ctx, InitState, FinalState),
        FinalState = st(NodesExplored, ValidFound, Truncated, StopReason, BestPool),
        select_top_proposals(BestPool, MaxAlt, SelectedRecords),
        maplist(record_to_proposal_dict, SelectedRecords, Proposals),
        Result = rec_result{
            proposals: Proposals,
            nodes_explored: NodesExplored,
            valid_combinations_found: ValidFound,
            search_truncated: Truncated,
            stop_reason: StopReason
        }
    ;   % Ningun candidato RAM cumple ram_minima_gb con capacidad conocida
        Result = rec_result{
            proposals: [],
            nodes_explored: 0,
            valid_combinations_found: 0,
            search_truncated: false,
            stop_reason: 'EXHAUSTED'
        }
    ).

missing_required_pool(Cpus, Boards, Rams, Storages, Gpus, Psus, Cases, GpuRequired) :-
    (   Cpus == []
    ;   Boards == []
    ;   Rams == []
    ;   Storages == []
    ;   Psus == []
    ;   Cases == []
    ;   GpuRequired == true, Gpus == []
    ),
    !.

% =============================================================================
% Recorrido recursivo con poda por cota inferior y limite de nodos/tiempo
% =============================================================================

check_limits(Ctx, st(N, V, _, _, Pool), st(N, V, true, 'MAX_NODES_REACHED', Pool)) :-
    N >= Ctx.max_nodes,
    !.
check_limits(Ctx, st(N, V, _, _, Pool), st(N, V, true, 'TIME_LIMIT_REACHED', Pool)) :-
    get_time(Now),
    Now >= Ctx.deadline,
    !.

search_cpus([], _Ctx, State, State) :- !.
search_cpus(_, Ctx, StateIn, StateOut) :-
    check_limits(Ctx, StateIn, StateOut),
    !.
search_cpus([Cpu | Rest], Ctx, StateIn, StateOut) :-
    inc_node(StateIn, State1),
    comp_price(Cpu, CpuPrice),
    Bounds = Ctx.bounds,
    MinAfterCpu is Bounds.min_board + Bounds.min_ram + Bounds.min_gpu_req
                 + Bounds.min_case + Bounds.min_psu + Bounds.min_storage,
    (   CpuPrice + MinAfterCpu =< Ctx.budget,
        cpu_video_branch_viable(Cpu, Ctx.gpu_required, Ctx.gpus)
    ->  search_boards(Ctx.boards, Cpu, CpuPrice, Ctx, State1, State2)
    ;   State2 = State1
    ),
    search_cpus(Rest, Ctx, State2, StateOut).

cpu_video_branch_viable(_Cpu, true, _Gpus) :- !.
cpu_video_branch_viable(_Cpu, false, Gpus) :-
    Gpus \== [],
    !.
cpu_video_branch_viable(Cpu, false, []) :-
    get_dict_def(igpu, Cpu, null, true).

search_boards([], _Cpu, _CpuPrice, _Ctx, State, State) :- !.
search_boards(_, _Cpu, _CpuPrice, Ctx, StateIn, StateOut) :-
    check_limits(Ctx, StateIn, StateOut),
    !.
search_boards([Board | Rest], Cpu, CpuPrice, Ctx, StateIn, StateOut) :-
    inc_node(StateIn, State1),
    comp_price(Board, BoardPrice),
    Cost2 is CpuPrice + BoardPrice,
    Bounds = Ctx.bounds,
    MinAfterBoard is Bounds.min_ram + Bounds.min_gpu_req
                   + Bounds.min_case + Bounds.min_psu + Bounds.min_storage,
    (   Cost2 + MinAfterBoard =< Ctx.budget,
        socket_compatible_quick(Cpu, Board)
    ->  search_rams(Ctx.rams, Cpu, Board, Cost2, Ctx, State1, State2)
    ;   State2 = State1
    ),
    search_boards(Rest, Cpu, CpuPrice, Ctx, State2, StateOut).

search_rams([], _Cpu, _Board, _Cost2, _Ctx, State, State) :- !.
search_rams(_, _Cpu, _Board, _Cost2, Ctx, StateIn, StateOut) :-
    check_limits(Ctx, StateIn, StateOut),
    !.
search_rams([Ram | Rest], Cpu, Board, Cost2, Ctx, StateIn, StateOut) :-
    ram_candidate_quantities(Ram, Board, Ctx.ram_min_gb, Qtys),
    search_ram_qtys(Qtys, Ram, Cpu, Board, Cost2, Ctx, StateIn, State2),
    search_rams(Rest, Cpu, Board, Cost2, Ctx, State2, StateOut).

search_ram_qtys([], _Ram, _Cpu, _Board, _Cost2, _Ctx, State, State) :- !.
search_ram_qtys(_, _Ram, _Cpu, _Board, _Cost2, Ctx, StateIn, StateOut) :-
    check_limits(Ctx, StateIn, StateOut),
    !.
search_ram_qtys([Qty | RestQ], Ram, Cpu, Board, Cost2, Ctx, StateIn, StateOut) :-
    inc_node(StateIn, State1),
    comp_price(Ram, RamUnitPrice),
    RamLinePrice is RamUnitPrice * Qty,
    Cost3 is Cost2 + RamLinePrice,
    Bounds = Ctx.bounds,
    MinAfterRam is Bounds.min_gpu_req + Bounds.min_case + Bounds.min_psu + Bounds.min_storage,
    (   Cost3 + MinAfterRam =< Ctx.budget,
        ram_compatible_quick(Ram, Qty, Cpu, Board)
    ->  gpu_options_for_cpu(Cpu, Ctx.gpu_required, Ctx.gpus, GpuOpts),
        search_gpus(GpuOpts, Cpu, Board, Ram, Qty, Cost3, Ctx, State1, State2)
    ;   State2 = State1
    ),
    search_ram_qtys(RestQ, Ram, Cpu, Board, Cost2, Ctx, State2, StateOut).

gpu_options_for_cpu(_Cpu, true, Gpus, Gpus) :- !.
gpu_options_for_cpu(Cpu, false, Gpus, [none | Gpus]) :-
    get_dict_def(igpu, Cpu, null, true),
    !.
gpu_options_for_cpu(_Cpu, false, Gpus, Gpus).

search_gpus([], _Cpu, _Board, _Ram, _RamQty, _Cost3, _Ctx, State, State) :- !.
search_gpus(_, _Cpu, _Board, _Ram, _RamQty, _Cost3, Ctx, StateIn, StateOut) :-
    check_limits(Ctx, StateIn, StateOut),
    !.
search_gpus([GpuOpt | Rest], Cpu, Board, Ram, RamQty, Cost3, Ctx, StateIn, StateOut) :-
    inc_node(StateIn, State1),
    gpu_opt_price(GpuOpt, GpuPrice),
    Cost4 is Cost3 + GpuPrice,
    Bounds = Ctx.bounds,
    MinAfterGpu is Bounds.min_case + Bounds.min_psu + Bounds.min_storage,
    (   Cost4 + MinAfterGpu =< Ctx.budget
    ->  search_cases(Ctx.cases, Cpu, Board, Ram, RamQty, GpuOpt, Cost4, Ctx, State1, State2)
    ;   State2 = State1
    ),
    search_gpus(Rest, Cpu, Board, Ram, RamQty, Cost3, Ctx, State2, StateOut).

search_cases([], _Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Cost4, _Ctx, State, State) :- !.
search_cases(_, _Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Cost4, Ctx, StateIn, StateOut) :-
    check_limits(Ctx, StateIn, StateOut),
    !.
search_cases([Case | Rest], Cpu, Board, Ram, RamQty, GpuOpt, Cost4, Ctx, StateIn, StateOut) :-
    inc_node(StateIn, State1),
    comp_price(Case, CasePrice),
    Cost5 is Cost4 + CasePrice,
    Bounds = Ctx.bounds,
    MinAfterCase is Bounds.min_psu + Bounds.min_storage,
    (   Cost5 + MinAfterCase =< Ctx.budget,
        case_compatible_quick(Case, Board, GpuOpt)
    ->  search_psus(Ctx.psus, Cpu, Board, Ram, RamQty, GpuOpt, Case, Cost5, Ctx, State1, State2)
    ;   State2 = State1
    ),
    search_cases(Rest, Cpu, Board, Ram, RamQty, GpuOpt, Cost4, Ctx, State2, StateOut).

search_psus([], _Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Case, _Cost5, _Ctx, State, State) :- !.
search_psus(_, _Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Case, _Cost5, Ctx, StateIn, StateOut) :-
    check_limits(Ctx, StateIn, StateOut),
    !.
search_psus([Psu | Rest], Cpu, Board, Ram, RamQty, GpuOpt, Case, Cost5, Ctx, StateIn, StateOut) :-
    inc_node(StateIn, State1),
    comp_price(Psu, PsuPrice),
    Cost6 is Cost5 + PsuPrice,
    Bounds = Ctx.bounds,
    (   Cost6 + Bounds.min_storage =< Ctx.budget,
        psu_compatible_quick(Psu, Case, GpuOpt)
    ->  search_storages(
            Ctx.storages, Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, Cost6, Ctx, State1, State2
        )
    ;   State2 = State1
    ),
    search_psus(Rest, Cpu, Board, Ram, RamQty, GpuOpt, Case, Cost5, Ctx, State2, StateOut).

search_storages([], _Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Case, _Psu, _Cost6, _Ctx, State, State) :- !.
search_storages(_, _Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Case, _Psu, _Cost6, Ctx, StateIn, StateOut) :-
    check_limits(Ctx, StateIn, StateOut),
    !.
search_storages([Storage | Rest], Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, Cost6, Ctx, StateIn, StateOut) :-
    inc_node(StateIn, State1),
    comp_price(Storage, StoragePrice),
    TotalCents is Cost6 + StoragePrice,
    (   TotalCents =< Ctx.budget,
        storage_compatible_quick(Storage, Board)
    ->  evaluate_leaf_candidate(
            Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, Storage, TotalCents, Ctx, State1, State2
        )
    ;   State2 = State1
    ),
    search_storages(Rest, Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, Cost6, Ctx, State2, StateOut).

% =============================================================================
% Validacion completa de hoja reutilizando smartpc_compat:evaluate_configuration/2
% =============================================================================

evaluate_leaf_candidate(Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, Storage, TotalCents, Ctx, StateIn, StateOut) :-
    put_dict(quantity, Ram, RamQty, RamWithQty),
    (   GpuOpt == none
    ->  LeafComps = [Cpu, Board, RamWithQty, Storage, Psu, Case]
    ;   LeafComps = [Cpu, Board, RamWithQty, Storage, GpuOpt, Psu, Case]
    ),
    evaluate_configuration(data{components: LeafComps, chipset_matrix: Ctx.matrix}, EvalRes),
    (   EvalRes.overall_status \== 'INCOMPATIBLE',
        video_output_satisfied(GpuOpt, EvalRes.rules),
        EvalRes.is_complete == true
    ->  count_conditional_rules(EvalRes.rules, CondCount),
        compute_allocation_penalty_bp(
            Ctx.profile_rules, Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, TotalCents, DevPenaltyBp
        ),
        UnusedCents is Ctx.budget - TotalCents,
        build_selection_items(Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, Storage, Items, SigAtom, CoreKey),
        RankKey = rk(CondCount, DevPenaltyBp, UnusedCents, SigAtom),
        Record = rec(RankKey, CoreKey, SigAtom, TotalCents, CondCount, DevPenaltyBp, UnusedCents, Items),
        record_valid_proposal(Record, Ctx.pool_cap, StateIn, StateOut)
    ;   StateOut = StateIn
    ).

video_output_satisfied(GpuOpt, _Rules) :-
    GpuOpt \== none,
    !.
video_output_satisfied(none, Rules) :-
    member(Rule, Rules),
    Rule.rule_code == 'VIDEO_OUTPUT',
    !,
    Rule.logical_conclusion == 'COMPATIBLE'.

count_conditional_rules([], 0).
count_conditional_rules([R | Rest], Count) :-
    count_conditional_rules(Rest, RestCount),
    (   R.status == 'CONDICIONAL'
    ->  Count is RestCount + 1
    ;   Count = RestCount
    ).

% =============================================================================
% Penalizacion entera exacta por desviacion de reparto orientativo (en bp)
% =============================================================================

compute_allocation_penalty_bp([], _Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Case, _Psu, _TotalCents, 0) :- !.
compute_allocation_penalty_bp([Rule | Rest], Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, TotalCents, Penalty) :-
    compute_allocation_penalty_bp(Rest, Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, TotalCents, RestPen),
    get_nonnull_atom_rec(role, Rule, Role),
    (   Role == 'GPU', GpuOpt == none
    ->  Penalty = RestPen
    ;   role_line_cents(Role, Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, RoleCents),
        TotalCents > 0
    ->  ShareBp is (RoleCents * 10000) // TotalCents,
        get_dict_def(porcentaje_min_bp, Rule, null, MinBp),
        get_dict_def(porcentaje_max_bp, Rule, null, MaxBp),
        get_dict_def(prioridad, Rule, 5, Prio),
        (   number(MinBp), ShareBp < MinBp
        ->  Dev is MinBp - ShareBp
        ;   number(MaxBp), ShareBp > MaxBp
        ->  Dev is ShareBp - MaxBp
        ;   Dev = 0
        ),
        Weight is max(1, 8 - Prio),
        Penalty is RestPen + (Dev * Weight)
    ;   Penalty = RestPen
    ).

role_line_cents('CPU', Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Case, _Psu, C) :- !, comp_price(Cpu, C).
role_line_cents('PLACA', _Cpu, Board, _Ram, _RamQty, _GpuOpt, _Case, _Psu, C) :- !, comp_price(Board, C).
role_line_cents('RAM', _Cpu, _Board, Ram, RamQty, _GpuOpt, _Case, _Psu, C) :- !, comp_price(Ram, U), C is U * RamQty.
role_line_cents('GPU', _Cpu, _Board, _Ram, _RamQty, GpuOpt, _Case, _Psu, C) :- !, gpu_opt_price(GpuOpt, C).
role_line_cents('GABINETE', _Cpu, _Board, _Ram, _RamQty, _GpuOpt, Case, _Psu, C) :- !, comp_price(Case, C).
role_line_cents('FUENTE', _Cpu, _Board, _Ram, _RamQty, _GpuOpt, _Case, Psu, C) :- !, comp_price(Psu, C).

% =============================================================================
% Poda rapida compatible con compatibility.pl (solo descarta conflictos seguros)
% =============================================================================

socket_compatible_quick(Cpu, Board) :-
    (   get_nonnull_atom_rec(socket, Cpu, S1),
        get_nonnull_atom_rec(socket, Board, S2)
    ->  S1 == S2
    ;   true
    ).

ram_compatible_quick(Ram, Qty, Cpu, Board) :-
    (   get_nonnull_atom_rec(memory_type, Ram, RamMem),
        get_nonnull_atom_rec(memory_type, Board, BoardMem)
    ->  RamMem == BoardMem
    ;   true
    ),
    (   get_nonnull_atom_rec(memory_type, Ram, RamMem2),
        get_nonempty_atom_list_rec(memory_types, Cpu, CpuMems)
    ->  memberchk(RamMem2, CpuMems)
    ;   true
    ),
    (   get_nonnull_number_rec(modules, Ram, Mods),
        get_nonnull_number_rec(memory_slots, Board, Slots)
    ->  Mods * Qty =< Slots
    ;   true
    ),
    (   get_nonnull_number_rec(capacity_gb, Ram, Cap),
        get_nonnull_number_rec(memory_max_gb, Board, MaxGb)
    ->  Cap * Qty =< MaxGb
    ;   true
    ).

case_compatible_quick(Case, Board, GpuOpt) :-
    (   get_nonnull_atom_rec(form_factor, Board, BoardFF),
        get_nonempty_atom_list_rec(supported_form_factors, Case, CaseFFs)
    ->  memberchk(BoardFF, CaseFFs)
    ;   true
    ),
    (   GpuOpt \== none,
        get_nonnull_number_rec(length_mm, GpuOpt, GpuLen),
        get_nonnull_number_rec(gpu_max_length_mm, Case, MaxGpuLen)
    ->  GpuLen =< MaxGpuLen
    ;   true
    ).

psu_compatible_quick(Psu, Case, GpuOpt) :-
    (   get_nonnull_number_rec(length_mm, Psu, PsuLen),
        get_nonnull_number_rec(psu_max_length_mm, Case, MaxPsuLen)
    ->  PsuLen =< MaxPsuLen
    ;   true
    ),
    (   GpuOpt \== none,
        get_nonnull_number_rec(psu_continuous_w, Psu, PsuW),
        get_nonnull_number_rec(gpu_recommended_psu_w, GpuOpt, RecW)
    ->  PsuW >= RecW
    ;   true
    ).

storage_compatible_quick(Storage, Board) :-
    (   get_nonnull_atom_rec(storage_bus, Storage, 'M2'),
        get_nonnull_number_rec(m2_slots, Board, M2Slots)
    ->  M2Slots >= 1
    ;   get_nonnull_atom_rec(storage_bus, Storage, 'SATA'),
        get_nonnull_number_rec(sata_ports, Board, SataPorts)
    ->  SataPorts >= 1
    ;   true
    ).

% =============================================================================
% Cantidades admisibles de kits RAM (sin multiplicar capacidad por modulos)
% =============================================================================

ram_candidate_quantities(Ram, Board, RamMinGb, Qtys) :-
    get_nonnull_number_rec(capacity_gb, Ram, KitCap),
    KitCap > 0,
    !,
    (   get_nonnull_number_rec(modules, Ram, Mods),
        Mods > 0,
        get_nonnull_number_rec(memory_slots, Board, Slots)
    ->  MaxBySlots is floor(Slots / Mods),
        MaxKits is min(4, max(0, MaxBySlots))
    ;   MaxKits = 4
    ),
    findall(Q, (
        between(1, MaxKits, Q),
        KitCap * Q >= RamMinGb
    ), ValidQtys),
    % Mantener hasta las 2 menores cantidades validas (evita inflar arbol innecesariamente)
    take_first_n(2, ValidQtys, Qtys).
ram_candidate_quantities(_Ram, _Board, _RamMinGb, []).

min_ram_feasible_cost(Rams, RamMinGb, MinCost) :-
    findall(Cost, (
        member(Ram, Rams),
        get_nonnull_number_rec(capacity_gb, Ram, KitCap),
        KitCap > 0,
        comp_price(Ram, UnitPrice),
        between(1, 4, Q),
        KitCap * Q >= RamMinGb,
        Cost is UnitPrice * Q
    ), Costs),
    Costs \== [],
    min_list(Costs, MinCost).

% =============================================================================
% Acumulador acotado, deduplicacion y seleccion determinista top-K
% =============================================================================

inc_node(st(N, V, T, R, Pool), st(N1, V, T, R, Pool)) :-
    N1 is N + 1.

record_valid_proposal(Record, PoolCap, st(N, V, T, R, PoolIn), st(N, V1, T, R, PoolOut)) :-
    V1 is V + 1,
    Record = rec(_, _, SigAtom, _, _, _, _, _),
    (   member(rec(_, _, SigAtom, _, _, _, _, _), PoolIn)
    ->  PoolOut = PoolIn
    ;   insert_sorted_rec(Record, PoolIn, Sorted),
        % Preserve the cheapest and most expensive feasible records as well as
        % the best profile allocations. Otherwise the rank-only reservoir loses
        % every economical build before final selection.
        take_first_n(PoolCap, Sorted, Ranked),
        sort_records_by_price(Sorted, ByPrice),
        take_first_n(PoolCap, ByPrice, Cheap),
        reverse(ByPrice, DescPrice),
        take_first_n(PoolCap, DescPrice, Expensive),
        append([Ranked, Cheap, Expensive], Keep),
        sort(Keep, Unique),
        sort_records_by_rank(Unique, PoolOut)
    ).

insert_sorted_rec(Rec, [], [Rec]) :- !.
insert_sorted_rec(Rec, [H | T], [Rec, H | T]) :-
    Rec = rec(K1, _, _, _, _, _, _, _),
    H = rec(K2, _, _, _, _, _, _, _),
    K1 @=< K2,
    !.
insert_sorted_rec(Rec, [H | T], [H | Rest]) :-
    insert_sorted_rec(Rec, T, Rest).

% Seleccion determinista: prioriza combinaciones con nucleo (CPU, PLACA, GPU) distinto
% para ofrecer alternativas variadas, y completa si faltan cupos con las mejores restantes.
select_top_proposals(BestPool, MaxAlt, Selected) :-
    sort_records_by_price(BestPool, ByPrice),
    select_price_alternatives(ByPrice, MaxAlt, Selected).

select_price_alternatives([], _, []) :- !.
select_price_alternatives(Pool, 1, [Best]) :- !,
    sort_records_by_rank(Pool, [Best | _]).
select_price_alternatives([Only], _, [Only]) :- !.
select_price_alternatives([Cheap | Rest], MaxAlt, Selected) :-
    append(Middle, [High], Rest),
    (   (MaxAlt =:= 2 ; Middle == [])
    ->  Selected = [Cheap, High]
    ;   Cheap = rec(_, _, _, LowCost, _, _, _, _),
        High = rec(_, _, _, HighCost, _, _, _, _),
        Target is (LowCost + HighCost) // 2,
        findall(key(Distance, Rank)-Record, (
            member(Record, Middle),
            Record = rec(Rank, _, _, Cost, _, _, _, _),
            Distance is abs(Cost - Target)
        ), Tagged),
        keysort(Tagged, [_-Balanced | _]),
        Selected = [Cheap, Balanced, High]
    ).

sort_records_by_price(Records, Sorted) :-
    findall(key(Cost, Rank)-Record, (
        member(Record, Records), Record = rec(Rank, _, _, Cost, _, _, _, _)
    ), Tagged),
    keysort(Tagged, Ordered),
    maplist(untag_rank, Ordered, Sorted).

pick_diverse_cores([], _Limit, _SeenCores, [], []) :- !.
pick_diverse_cores(Rest, 0, _SeenCores, [], Rest) :- !.
pick_diverse_cores([Rec | Rest], Limit, SeenCores, Diverse, Remaining) :-
    Rec = rec(_, CoreKey, _, _, _, _, _, _),
    (   memberchk(CoreKey, SeenCores)
    ->  Remaining = [Rec | RestRem],
        pick_diverse_cores(Rest, Limit, SeenCores, Diverse, RestRem)
    ;   Limit1 is Limit - 1,
        Diverse = [Rec | RestDiv],
        pick_diverse_cores(Rest, Limit1, [CoreKey | SeenCores], RestDiv, Remaining)
    ).

sort_records_by_rank(Records, Sorted) :-
    maplist(tag_rank, Records, Tagged),
    keysort(Tagged, SortedTagged),
    maplist(untag_rank, SortedTagged, Sorted).

tag_rank(Rec, Key-Rec) :-
    Rec = rec(Key, _, _, _, _, _, _, _).
untag_rank(_Key-Rec, Rec).

record_to_proposal_dict(
    rec(_, _, SigAtom, TotalCents, CondCount, DevPenaltyBp, UnusedCents, Items),
    proposal{
        signature: SigAtom,
        total_cents: TotalCents,
        conditional_rule_count: CondCount,
        allocation_deviation_penalty_bp: DevPenaltyBp,
        unused_budget_cents: UnusedCents,
        items: Items
    }
).

build_selection_items(Cpu, Board, Ram, RamQty, GpuOpt, Case, Psu, Storage, Items, SigAtom, CoreKey) :-
    comp_id_rec(Cpu, CpuId),
    comp_id_rec(Board, BoardId),
    comp_id_rec(Ram, RamId),
    comp_id_rec(Storage, StorageId),
    comp_id_rec(Psu, PsuId),
    comp_id_rec(Case, CaseId),
    (   GpuOpt == none
    ->  GpuTag = 'NONE',
        Items = [
            item{product_id: CpuId, role: 'CPU', quantity: 1},
            item{product_id: BoardId, role: 'PLACA', quantity: 1},
            item{product_id: RamId, role: 'RAM', quantity: RamQty},
            item{product_id: StorageId, role: 'ALMACENAMIENTO', quantity: 1},
            item{product_id: PsuId, role: 'FUENTE', quantity: 1},
            item{product_id: CaseId, role: 'GABINETE', quantity: 1}
        ]
    ;   comp_id_rec(GpuOpt, GpuId),
        GpuTag = GpuId,
        Items = [
            item{product_id: CpuId, role: 'CPU', quantity: 1},
            item{product_id: BoardId, role: 'PLACA', quantity: 1},
            item{product_id: RamId, role: 'RAM', quantity: RamQty},
            item{product_id: StorageId, role: 'ALMACENAMIENTO', quantity: 1},
            item{product_id: GpuId, role: 'GPU', quantity: 1},
            item{product_id: PsuId, role: 'FUENTE', quantity: 1},
            item{product_id: CaseId, role: 'GABINETE', quantity: 1}
        ]
    ),
    CoreKey = core(CpuId, BoardId, GpuTag),
    format(atom(SigAtom), 'CPU:~w|PLACA:~w|RAM:~w:~w|ALM:~w|GPU:~w|PSU:~w|CASE:~w',
           [CpuId, BoardId, RamId, RamQty, StorageId, GpuTag, PsuId, CaseId]).

% =============================================================================
% Auxiliares puros
% =============================================================================

profile_requires_gpu(Profile, true) :-
    get_dict_def(requiere_gpu_dedicada, Profile, false, true),
    !.
profile_requires_gpu(Profile, true) :-
    get_dict_def(rules, Profile, [], Rules),
    member(R, Rules),
    get_nonnull_atom_rec(role, R, 'GPU'),
    get_dict_def(obligatorio, R, false, true),
    !.
profile_requires_gpu(_Profile, false).

get_role_pool(RoleAtom, CandidatesDict, List) :-
    get_dict_def(RoleAtom, CandidatesDict, [], Raw),
    (   is_list(Raw) -> List = Raw ; List = [] ).

min_pool_price(Pool, MinPrice) :-
    maplist(comp_price, Pool, Prices),
    min_list(Prices, MinPrice).

comp_price(Comp, Price) :-
    get_dict_def(price_cents, Comp, 0, Price).

gpu_opt_price(none, 0) :- !.
gpu_opt_price(Gpu, Price) :-
    comp_price(Gpu, Price).

comp_id_rec(Comp, IdAtom) :-
    get_dict_def(id, Comp, '', Raw),
    to_atom_rec(Raw, IdAtom).

get_dict_def(Key, Dict, _Default, Val) :-
    is_dict(Dict),
    get_dict(Key, Dict, Val),
    !.
get_dict_def(_Key, _Dict, Default, Default).

get_nonnull_atom_rec(Key, Dict, AtomVal) :-
    get_dict_def(Key, Dict, null, Raw),
    Raw \== null,
    Raw \== '',
    Raw \== "",
    to_atom_rec(Raw, AtomVal).

get_nonnull_number_rec(Key, Dict, NumVal) :-
    get_dict_def(Key, Dict, null, Raw),
    number(Raw),
    NumVal = Raw.

get_nonempty_atom_list_rec(Key, Dict, AtomList) :-
    get_dict_def(Key, Dict, null, RawList),
    is_list(RawList),
    RawList \== [],
    maplist(to_atom_rec, RawList, AtomList).

to_atom_rec(X, A) :-
    atom(X), !, A = X.
to_atom_rec(X, A) :-
    string(X), !, atom_string(A, X).
to_atom_rec(X, A) :-
    number(X), !, atom_number(A, X).

take_first_n(0, _List, []) :- !.
take_first_n(_N, [], []) :- !.
take_first_n(N, [H | T], [H | Rest]) :-
    N > 0,
    N1 is N - 1,
    take_first_n(N1, T, Rest).
