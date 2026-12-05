/*  SmartPC — Punto de entrada principal del módulo SWI-Prolog
 *
 *  Fase 1: predicados técnicos de smoke check.
 *  Fase 4A: motor explicable de compatibilidad (rules/compatibility.pl).
 *  Fase 5A: motor declarativo de recomendación por presupuesto (rules/recommendation.pl).
 */

:- module(smartpc_main, [
    smartpc_engine_status/1,
    smartpc_smoke_add/3,
    evaluate_configuration/2,
    evaluate_configuration_json/3,
    evaluate_stdin_json/0,
    evaluate_candidates_json/3,
    evaluate_candidates_stdin_json/0,
    recommend_configurations/2,
    recommend_configurations_json/3,
    recommend_stdin_json/0
]).

:- use_module(rules/compatibility).
:- use_module(rules/recommendation).

smartpc_engine_status(ready).

smartpc_smoke_add(A, B, Sum) :-
    integer(A),
    integer(B),
    Sum is A + B.
