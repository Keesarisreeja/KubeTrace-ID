from kubetrace_id.evaluation import metrics
from kubetrace_id.models import AttributionResult,GroundTruth

def test_metrics_excludes_markers():
    truth=[GroundTruth('e1','t','s1','u1','e1',False),GroundTruth('m','t','s1','u1','e1',True)]
    pred=[AttributionResult('e1','m','u1','s',1,None,1,False,'ok',1),AttributionResult('m','m','u2','s',1,None,1,False,'ok',1)]
    m=metrics(pred,truth)
    assert m['n']==1 and m['correct']==1 and m['wrong']==0


def test_negative_control_assignment_is_counted_as_false_association():
    truth=[GroundTruth('n1','t','noise1','__NO_USER__','n1',False,True)]
    assigned=[AttributionResult('n1','m','kt-alice','a',.9,None,.9,False,'x',1)]
    abstain=[AttributionResult('n1','m',None,None,.4,.39,.01,True,'ambiguous',2)]
    ma=metrics(assigned,truth)
    mb=metrics(abstain,truth)
    assert ma['false_association_rate']==1.0 and ma['wrong']==1
    assert mb['false_association_rate']==0.0 and mb['correct']==1
