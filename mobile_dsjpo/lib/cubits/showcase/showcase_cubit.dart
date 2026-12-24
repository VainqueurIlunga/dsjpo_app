import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../core/api/api_exception.dart';
import '../../data/models/showcase.dart';
import '../../data/repositories/catalog_repository.dart';
import '../status.dart';

class ShowcaseState extends Equatable {
  const ShowcaseState({this.status = Status.initial, this.showcase = const Showcase(), this.error});

  final Status status;
  final Showcase showcase;
  final String? error;

  @override
  List<Object?> get props => [status, showcase, error];
}

class ShowcaseCubit extends Cubit<ShowcaseState> {
  ShowcaseCubit(this._repository) : super(const ShowcaseState());

  final CatalogRepository _repository;

  Future<void> load() async {
    emit(ShowcaseState(status: Status.loading, showcase: state.showcase));
    try {
      emit(ShowcaseState(status: Status.ready, showcase: await _repository.showcase()));
    } on ApiException catch (error) {
      emit(ShowcaseState(status: Status.failure, showcase: state.showcase, error: error.message));
    }
  }
}
