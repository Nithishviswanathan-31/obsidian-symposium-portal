def test_competition_ranking_policy():
    scores = [100, 100, 80]
    ranks = []
    last = None
    for index, score in enumerate(scores, 1):
        if score != last:
            rank = index
            last = score
        ranks.append(rank)
    assert ranks == [1, 1, 3]
