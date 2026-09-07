using KSerialization;
using System;
using System.Reflection;
using UnityEngine;

[SerializationConfig(MemberSerialization.OptIn)]
public class Boiler : StateMachineComponent<Boiler.StatesInstance>
{
    private static readonly EventSystem.IntraObjectHandler<Boiler> OnStorageChangeDelegate = new EventSystem.IntraObjectHandler<Boiler>((component, data) => component.smi.RefreshContainerVisual());

    protected override void OnSpawn()
    {
        base.OnSpawn();
        base.smi.StartSM();
        base.Subscribe<Boiler>((int)GameHashes.OnStorageChange, OnStorageChangeDelegate);
    }

    private bool CheckCanConvert()
    {
        if (this.converters == null)
        {
            this.converters = base.GetComponents<ElementConverter>();
        }
        for (int i = 0; i < this.converters.Length; i++)
        {
            if (this.converters[i].CanConvertAtAll())
            {
                return true;
            }
        }
        return false;
    }

    [MyCmpGet]
    private Operational operational;

    private ElementConverter[] converters;

    private static readonly FieldInfo SubstanceAnimsField = typeof(Substance).GetField( "anims",BindingFlags.Instance |BindingFlags.Public |BindingFlags.NonPublic);

    public class StatesInstance : GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.GameInstance
    {
        public StatesInstance(Boiler smi) : base(smi)
        {
            this.meter = new MeterController(base.GetComponent<KBatchedAnimController>(), "meter_target", "meter", Meter.Offset.Infront, Grid.SceneLayer.NoLayer, new string[]
            {
                "meter_target",
                "meter_arrow",
                "meter_scale"
            });
            this.meter.meterController.GetComponent<KBatchedAnimTracker>().synchronizeEnabledState = false;
            this.meter.meterController.enabled = false;
        }

        public void RefreshContainerVisual()
        {
            PrimaryElement primaryElement = this.GetFirstPrimaryElement();
            this.meter.meterController.enabled = primaryElement != null;
            if (primaryElement == null)
            {
                return;
            }

            Element element = primaryElement.Element;
            KBatchedAnimController controller = base.GetComponent<KBatchedAnimController>();
            controller.SetSymbolTint(new KAnimHashedString("leak_ceiling"), element.substance.colour);
            KAnimFile[] anims = SubstanceAnimsField?.GetValue(ElementLoader.FindElementByHash(SimHashes.Oxygen).substance) as KAnimFile[];
            this.meter.meterController.SwapAnims(anims);
            this.meter.meterController.Play("empty", KAnim.PlayMode.Paused, 1f, 0f);

            Color32 colour = element.substance.colour;
            colour.a = byte.MaxValue;

            GameUtil.TintLiquidSymbolOnBuilding("meter_fill", this.meter.meterController, element);
            GameUtil.TintLiquidSymbolOnBuilding("water1", this.meter.meterController, element);
            GameUtil.TintLiquidSymbolOnBuilding("substance_tinter", this.meter.meterController, element);
            this.meter.SetSymbolTint(new KAnimHashedString("substance_tinter_cap"), colour);
            this.meter.SetPositionPercent(Mathf.Clamp01(this.storage.RemainingCapacity() / this.storage.capacityKg));
        }

        private PrimaryElement GetFirstPrimaryElement()
        {
            for (int i = 0; i < this.storage.Count; i++)
            {
                GameObject item = this.storage[i];
                if (item == null)
                {
                    continue;
                }

                PrimaryElement primaryElement = item.GetComponent<PrimaryElement>();
                if (primaryElement != null && primaryElement.Mass > 0f)
                {
                    return primaryElement;
                }
            }
            return null;
        }

        [MyCmpGet]
        private Storage storage;

        private MeterController meter;
    }

    public class States : GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler>
    {
        public override void InitializeStates(out StateMachine.BaseState default_state)
        {
            default_state = this.off;
            this.off.PlayAnim("off").EventTransition(GameHashes.OperationalChanged, this.on, (Boiler.StatesInstance smi) => smi.master.operational.IsOperational);
            this.on.PlayAnim("on").EventTransition(GameHashes.OperationalChanged, this.off, (Boiler.StatesInstance smi) => !smi.master.operational.IsOperational).DefaultState(this.on.waiting);
            this.on.waiting.EventTransition(GameHashes.OnStorageChange, this.on.working_pre, (Boiler.StatesInstance smi) => smi.master.CheckCanConvert());
            this.on.working_pre.PlayAnim("working_pre").OnAnimQueueComplete(this.on.working);
            this.on.working.Enter(delegate (Boiler.StatesInstance smi)
            {
                smi.master.operational.SetActive(true, false);
                smi.RefreshContainerVisual();
            }).QueueAnim("working_loop", true, null).EventTransition(GameHashes.OnStorageChange, this.on.working_pst, (Boiler.StatesInstance smi) => !smi.master.CheckCanConvert()).Exit(delegate (Boiler.StatesInstance smi)
            {
                smi.master.operational.SetActive(false, false);
            });
            this.on.working_pst.PlayAnim("working_pst").OnAnimQueueComplete(this.on.waiting);
        }

        public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State off;

        public Boiler.States.OnStates on;

        public class OnStates : GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State
        {
            public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State waiting;

            public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State working_pre;

            public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State working;

            public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State working_pst;
        }
    }
}
