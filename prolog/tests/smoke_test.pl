/*  SmartPC — Pruebas técnicas aisladas de SWI-Prolog (Fase 1)
 *
 *  Ejecución desde la raíz del repositorio:
 *    swipl -q -s prolog/tests/smoke_test.pl -g "run_tests, halt"
 */

:- use_module('../main').

:- begin_tests(smartpc_smoke).

test(engine_status_is_ready) :-
    smartpc_engine_status(Status),
    Status == ready.

test(smoke_add_positive_integers) :-
    smartpc_smoke_add(12, 30, Sum),
    Sum =:= 42.

test(smoke_add_rejects_non_integer, [fail]) :-
    smartpc_smoke_add(not_an_int, 5, _).

:- end_tests(smartpc_smoke).
